# syno

Upload and download files to/from a Synology NAS via the FileStation API.

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
```

## Configuration

Set credentials via environment variables (or pass as CLI flags):

```bash
export SYNO_HOST="https://your-nas.synology.me:5001"
export SYNO_USER="your-username"
export SYNO_REMOTE_PATH="/your/default/remote/path"
export SYNO_PASS="yourpassword"
```

See `wrapper.sh.example` for a setup that reads the password from KeePassXC.

## Usage

```bash
# single file
syno ~/Downloads/book.m4a

# multiple files
syno file1.m4a file2.m4a

# pipe
ls *.m4a | syno

# custom destination
syno book.m4a --remote-path "/Audiobooks"

# download
syno --download /remote/path/file.m4a

# list folder
syno --list "/remote/path"
```

## Options

```
--host          NAS URL (env: SYNO_HOST)
--user          Username (env: SYNO_USER)
--password      Password (env: SYNO_PASS)
--remote-path   Destination path on the NAS (env: SYNO_REMOTE_PATH)
--no-overwrite  Do not overwrite existing files
--download      Download files from NAS instead of uploading
--output-dir    Local directory for downloaded files (default: current dir)
--list FOLDER   List folder contents and exit
```
