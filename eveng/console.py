"""
eveng/console.py — Telnet console interaction for EVE-NG nodes
Connects to node console ports to run commands and capture output.
"""
from __future__ import annotations
import asyncio
import re
from urllib.parse import urlparse


class ConsoleClient:
    """
    Async Telnet client for EVE-NG node consoles.
    EVE-NG exposes each node console as telnet://host:PORT
    """

    PROMPT_PATTERNS = [
        r"#\s*$",           # Cisco privileged exec
        r">\s*$",           # Cisco user exec
        r"\$\s*$",          # Linux shell
        r"]\s*$",           # MikroTik
        r"frr#\s*$",        # FRR vtysh
    ]

    def __init__(self, host: str, port: int, timeout: int = 30):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.reader: asyncio.StreamReader | None = None
        self.writer: asyncio.StreamWriter | None = None

    @classmethod
    def from_url(cls, url: str, timeout: int = 30) -> "ConsoleClient":
        """Parse telnet://host:port URL from EVE-NG node info."""
        parsed = urlparse(url)
        return cls(host=parsed.hostname, port=parsed.port, timeout=timeout)

    async def connect(self):
        self.reader, self.writer = await asyncio.wait_for(
            asyncio.open_connection(self.host, self.port),
            timeout=self.timeout
        )
        # Consume initial banner
        await self._read_until_prompt(timeout=10)

    async def send_command(self, command: str, timeout: int = 30) -> str:
        """Send a command and return the output."""
        self.writer.write((command + "\r\n").encode())
        await self.writer.drain()
        return await self._read_until_prompt(timeout=timeout)

    async def _read_until_prompt(self, timeout: int = 30) -> str:
        output = b""
        prompt_re = re.compile(
            "|".join(self.PROMPT_PATTERNS), re.MULTILINE
        )
        try:
            async with asyncio.timeout(timeout):
                while True:
                    chunk = await self.reader.read(1024)
                    if not chunk:
                        break
                    output += chunk
                    decoded = output.decode("utf-8", errors="replace")
                    if prompt_re.search(decoded):
                        return decoded
        except asyncio.TimeoutError:
            pass
        return output.decode("utf-8", errors="replace")

    async def close(self):
        if self.writer:
            self.writer.close()
            try:
                await self.writer.wait_closed()
            except Exception:
                pass

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, *args):
        await self.close()


async def push_config_via_console(
    console_url: str,
    config_text: str,
    device_type: str = "cisco_ios",
) -> bool:
    """
    Push configuration to a node via telnet console.
    Connects, dismisses IOS initial dialog, enters config mode,
    pastes config line by line, saves with write memory.
    Returns True on success.
    """
    host = console_url.replace("telnet://", "").split(":")[0]
    port_str = console_url.replace("telnet://", "").split(":")
    port = int(port_str[1]) if len(port_str) > 1 else 23

    client = ConsoleClient(host=host, port=port, timeout=30)
    print(f"[CONFIG PUSH] connecting to {host}:{port}")
    try:
        await client.connect()

        # Dismiss IOS initial configuration dialog
        for _ in range(3):
            await client.send_command("", timeout=5)
        await client.send_command("no", timeout=5)
        await client.send_command("", timeout=5)

        if device_type == "cisco_ios":
            await client.send_command("enable", timeout=5)
            await client.send_command("terminal length 0", timeout=5)
            await client.send_command("configure terminal", timeout=5)

            # Normalize literal \n from LLM JSON double-escaping
            normalized = config_text.replace("\\n", "\n").replace("\\r", "")
            # Paste config line by line (skip empty, ! and end)
            lines = [l.strip() for l in normalized.strip().splitlines()
                     if l.strip() and l.strip() != "!" and l.strip() != "end"]
            for line in lines:
                await client.send_command(line, timeout=5)
                print(f"[CONFIG PUSH]   {line}")

            await client.send_command("end", timeout=5)
            out = await client.send_command("write memory", timeout=15)
            print(f"[CONFIG PUSH] write memory: {out.strip()[-60:]}")

            # Verify
            out = await client.send_command("show ip interface brief", timeout=10)
            print(f"[CONFIG PUSH] interfaces:\n{out[:400]}")
            return True
        else:
            # For non-IOS: basic paste
            for line in config_text.strip().splitlines():
                if line.strip():
                    await client.send_command(line.strip(), timeout=5)
            return True
    except Exception as e:
        print(f"[CONFIG PUSH] error: {e}")
        return False
    finally:
        await client.close()


async def ping_via_console(
    console_url: str,
    dst_ip: str,
    device_type: str = "cisco_ios",
    count: int = 5,
) -> dict:
    """
    Connect to a node console and execute a ping, return structured result.
    device_type: cisco_ios | frr | mikrotik
    """
    host = console_url.replace("telnet://", "").split(":")[0]
    port = int(console_url.replace("telnet://", "").split(":")[1]) if ":" in console_url.replace("telnet://", "") else 23

    client = ConsoleClient(host=host, port=port, timeout=30)
    print(f"[PING DEBUG] connecting to {host}:{port} (device_type={device_type})")
    try:
        await client.connect()
        print(f"[PING DEBUG] connected OK")

        # ── Prepare console ──
        # Press Enter a few times to dismiss banners / initial dialog
        for _ in range(3):
            raw = await client.send_command("", timeout=5)
            if raw.strip():
                print(f"[PING DEBUG] banner: {raw.strip()[:200]}")
        # Handle IOS "initial configuration dialog" prompt
        await client.send_command("no", timeout=3)
        await client.send_command("", timeout=3)

        if device_type == "cisco_ios":
            # Enable mode + disable paging
            await client.send_command("enable", timeout=5)
            await client.send_command("terminal length 0", timeout=5)

            # Check interface status first
            iface_out = await client.send_command("show ip interface brief", timeout=10)
            print(f"[PING DEBUG] show ip int brief:\n{iface_out[:600]}")

        # ── Ping ──
        if device_type == "cisco_ios":
            cmd = f"ping {dst_ip}"
        elif device_type == "frr":
            cmd = f"ping -c {count} {dst_ip}"
        elif device_type == "mikrotik":
            cmd = f"/ping {dst_ip} count={count}"
        else:
            cmd = f"ping -c {count} {dst_ip}"

        print(f"[PING DEBUG] sending: {cmd}")
        output = await client.send_command(cmd, timeout=60)
        print(f"[PING DEBUG] ping output:\n{output[:500]}")

        # ── Traceroute (for diagnostics) ──
        if device_type == "cisco_ios":
            tr_out = await client.send_command(f"traceroute {dst_ip}", timeout=30)
            print(f"[PING DEBUG] traceroute:\n{tr_out[:500]}")
        else:
            tr_out = ""

        # Parse success rate
        success = _parse_ping_success(output, device_type)
        detail = f"{count}/{count} packets" if success else "ping failed"
        if not success and tr_out:
            detail += f"\ntraceroute: {tr_out.strip()[:200]}"
        print(f"[PING DEBUG] parsed success={success}")

        return {
            "dst_ip": dst_ip,
            "device_type": device_type,
            "command": cmd,
            "output": output,
            "success": success,
            "detail": detail,
        }
    except Exception as e:
        print(f"[PING DEBUG] exception: {e}")
        return {
            "dst_ip": dst_ip,
            "device_type": device_type,
            "success": False,
            "detail": str(e),
            "output": "",
        }
    finally:
        await client.close()


def _parse_ping_success(output: str, device_type: str) -> bool:
    """Parse ping output to determine if it succeeded."""
    lower = output.lower()
    # Cisco: "Success rate is 100 percent"
    if "success rate is 100" in lower:
        return True
    if "success rate is 0" in lower:
        return False
    # Linux/FRR: "5 packets transmitted, 5 received"
    m = re.search(r"(\d+) received", lower)
    if m and int(m.group(1)) > 0:
        return True
    # MikroTik: "sent=5 received=5"
    m = re.search(r"received=(\d+)", lower)
    if m and int(m.group(1)) > 0:
        return True
    return False
