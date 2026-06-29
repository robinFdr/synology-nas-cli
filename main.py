#!/usr/bin/env .venv/bin/python3
import argparse
import os
import sys

import requests
import urllib3
from requests_toolbelt import MultipartEncoder, MultipartEncoderMonitor
from tqdm import tqdm

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

DEFAULT_HOST = os.environ.get("SYNO_HOST", "")
DEFAULT_REMOTE_PATH = os.environ.get("SYNO_REMOTE_PATH", "")
DEFAULT_USER = os.environ.get("SYNO_USER", "")

class SynologyApiClient:
    def __init__(self, host: str, user: str, password: str):
        self.host = host.rstrip("/")
        self.session = requests.Session()
        self.session.verify = False
        self._login(user, password)

    def _login(self, user: str, password: str):
        r = self.session.post(f"{self.host}/webapi/auth.cgi", data={
            "api": "SYNO.API.Auth",
            "version": "3",
            "method": "login",
            "account": user,
            "passwd": password,
            "session": "FileStation",
            "format": "sid",
        })
        r.raise_for_status()
        data = r.json()
        if not data.get("success"):
            raise RuntimeError(f"Login failed: {data}")
        self.sid = data["data"]["sid"]
        self.session.cookies.set("id", self.sid)
        print(f"Logged in (SID: {self.sid[:8]}…)")

    def list_folder(self, folder_path: str) -> dict:
        r = self.session.post(f"{self.host}/webapi/entry.cgi", params={"sid": self.sid}, data={
            "api": "SYNO.FileStation.List",
            "version": "2",
            "method": "list",
            "folder_path": folder_path,
        })
        r.raise_for_status()
        return r.json()

    def upload(self, local_file: str, remote_path: str, overwrite: bool = True):
        file_size = os.path.getsize(local_file)
        filename = os.path.basename(local_file)
        print(f"Uploading: {filename} ({file_size / 1024**3:.2f} GB) → {remote_path}")

        with open(local_file, "rb") as f:
            encoder = MultipartEncoder(fields={
                "api": "SYNO.FileStation.Upload",
                "version": "2",
                "method": "upload",
                "path": remote_path,
                "create_parents": "true",
                "overwrite": "true" if overwrite else "false",
                "sid": self.sid,
                "file": (filename, f, "application/octet-stream"),
            })
            with tqdm(total=encoder.len, unit="B", unit_scale=True, unit_divisor=1024, desc=filename) as bar:
                monitor = MultipartEncoderMonitor(encoder, lambda m: bar.update(m.bytes_read - bar.n))
                response = self.session.post(
                    f"{self.host}/webapi/entry.cgi",
                    params={"sid": self.sid},
                    data=monitor,
                    headers={"Content-Type": monitor.content_type},
                )

        response.raise_for_status()
        result = response.json()
        if not result.get("success"):
            raise RuntimeError(f"Upload failed: {result}")
        print("✓ Done")
        return result

    def download(self, remote_file: str, local_dir: str = "."):
        filename = remote_file.split("/")[-1]
        local_path = os.path.join(os.path.abspath(os.path.expanduser(local_dir)), filename)
        print(f"Downloading: {filename} → {local_path}")

        with self.session.get(
            f"{self.host}/webapi/entry.cgi",
            params={
                "sid": self.sid,
                "api": "SYNO.FileStation.Download",
                "version": "2",
                "method": "download",
                "path": remote_file,
                "mode": "download",
            },
            stream=True,
        ) as r:
            r.raise_for_status()
            total = int(r.headers.get("Content-Length", 0)) or None
            with tqdm(total=total, unit="B", unit_scale=True, unit_divisor=1024, desc=filename) as bar:
                with open(local_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 64):
                        f.write(chunk)
                        bar.update(len(chunk))

        print("✓ Done")
        return local_path


def main():
    parser = argparse.ArgumentParser(description="Upload/download files to/from a Synology NAS via FileStation API")
    parser.add_argument("file", nargs="*", help="File(s) to upload (local paths) or download (NAS paths)")
    parser.add_argument("--host", default=DEFAULT_HOST, help="NAS URL (env: SYNO_HOST)")
    parser.add_argument("--user", default=DEFAULT_USER, help="Username (env: SYNO_USER)")
    parser.add_argument("--password", default=os.environ.get("SYNO_PASS"), help="Password (env: SYNO_PASS)")
    parser.add_argument("--remote-path", default=DEFAULT_REMOTE_PATH, help="Destination path on the NAS (env: SYNO_REMOTE_PATH)")
    parser.add_argument("--no-overwrite", action="store_true", help="Do not overwrite existing files")
    parser.add_argument("--list", metavar="FOLDER", help="List folder contents and exit")
    parser.add_argument("--download", action="store_true", help="Download files from NAS instead of uploading")
    parser.add_argument("--output-dir", default=".", help="Local directory for downloaded files (default: current dir)")
    args = parser.parse_args()

    if not args.host:
        parser.error("NAS host is required. Set --host or SYNO_HOST env var.")

    password = args.password
    if not password:
        import getpass
        password = getpass.getpass(f"Password for {args.user}@{args.host}: ")

    client = SynologyApiClient(args.host, args.user, password)

    if args.list:
        result = client.list_folder(args.list)
        import json
        print(json.dumps(result, indent=2, ensure_ascii=False))
        sys.exit(0)

    raw_files = args.file
    if not raw_files and not sys.stdin.isatty():
        raw_files = [line.rstrip("\n") for line in sys.stdin if line.strip()]

    if not raw_files:
        parser.error("No files specified.")

    if args.download:
        for remote_file in raw_files:
            client.download(remote_file, local_dir=args.output_dir)
    else:
        errors = []
        local_files = []
        for f in raw_files:
            path = os.path.abspath(os.path.expanduser(f))
            if not os.path.isfile(path):
                errors.append(path)
            else:
                local_files.append(path)

        if errors:
            for e in errors:
                print(f"Error: file not found: {e}", file=sys.stderr)
            sys.exit(1)

        for local_file in local_files:
            client.upload(local_file, args.remote_path, overwrite=not args.no_overwrite)


if __name__ == "__main__":
    main()
