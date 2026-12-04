"""Manual USB provisioning. Never selects a port or writes a config file."""
import argparse
import getpass
import ipaddress
import json
import time
import warnings

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("port",help="explicit USB serial port")
    args=parser.parse_args()
    # Never fall back to echoed input for either secret.
    warnings.simplefilter('error', getpass.GetPassWarning)
    from serial import Serial
    host=ipaddress.IPv4Address(input("Bridge private IPv4: ").strip())
    if not any(host in ipaddress.IPv4Network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")):
        parser.error("a private LAN IPv4 address is required")
    config=dict(command="pair",host=str(host),port=int(input("HTTP port [8765]: ") or 8765),
                ssid=input("Wi-Fi SSID: "),password=getpass.getpass("Wi-Fi password: "),
                token=getpass.getpass("Bridge pairing key: "),
                rtcOffsetMinutes=int(input("RTC local offset in minutes from UTC: ")),
                calendar=input("Calendar authority [empty, computer, phone]: ").strip(),
                provider=input("Selected weather provider [empty if unconfigured]: ").strip(),
                place=input("Selected weather place [empty if unconfigured]: ").strip())
    payload=json.dumps(config,ensure_ascii=False,separators=(",",":")).encode()+b"\n"
    if len(payload)>2048:parser.error("configuration exceeds device input limit")
    with Serial(args.port,115200,timeout=.25,write_timeout=2) as port:
        time.sleep(2)
        port.reset_input_buffer();port.write(payload);port.flush()
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            reply=port.readline(256)
            if b"[PAIR] saved" in reply:print("Configuration accepted. Device restarts.");return
            if b"[PAIR] invalid" in reply:raise SystemExit("Device rejected configuration.")
    raise SystemExit("No acknowledgement. Verify device and USB port before retrying.")
if __name__=="__main__":main()

