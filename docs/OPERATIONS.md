# Looking after an installed machine

For a machine installed with `SYNWAVE-OS/tools/install_cm5.py`. Both tools need Python 3.11 or newer and nothing else; `doctor.py` uses `openssl` for the certificate when it is there. Tested on made-up folders, not yet on a real installed machine.

## Health check

```bash
sudo python3 scripts/doctor.py --online
```

It changes nothing and prints no secret. It looks at the installed programs and their versions, the unit files, the settings (plain HTTP outside the machine, updates switched on without a public key, fault injection, state kept in memory only), the users file, the token of the first administrator left behind, the certificate and, with `--online`, the health of the server. `FAIL` gives exit code 1; `WARN` does not. `--root <folder>` checks a staging tree.

## Backup and restore

```bash
sudo python3 scripts/backup_machine.py create /root/synwave-settings.tgz
python3 scripts/backup_machine.py check /root/synwave-settings.tgz
sudo python3 scripts/backup_machine.py restore /root/synwave-settings.tgz          # prints the plan
sudo python3 scripts/backup_machine.py restore /root/synwave-settings.tgz --apply
```

The archive holds `/etc/synwave` (the certificate included, so that paired screens keep working after a restore) and the list of installed versions. A link among these files, or an empty folder, fails the backup instead of leaving something out. It is **not encrypted** and contains token digests and the key of the certificate: keep it as carefully as the machine. It is written readable by its owner only, is never overwritten and is refused inside a git repository. A damaged or altered archive is refused as a whole. Restore does not write the list of installed versions and restarts nothing: restart `synwave-server` and `synwave-web` afterwards.

### With the state of the server

Users with a password, alarms and the audit live in the data folder of the server (`/var/lib/synwave/data`). `--data` puts them in the archive too, with their key (the history of the readings is left out, since it grows large); stop the server so that the files do not change while they are read, and stop it before putting them back (restore refuses otherwise):

```bash
sudo systemctl stop synwave-server
sudo python3 scripts/backup_machine.py create /root/synwave-all.tgz --data
sudo systemctl start synwave-server

sudo systemctl stop synwave-server
sudo python3 scripts/backup_machine.py restore /root/synwave-all.tgz --apply
sudo systemctl restart synwave-server synwave-web
```

The server also has its own encrypted backup (`/api/admin/backup`, see the API page of SYNWAVE-SERVER). Only `check` and reading the plan of an archive you own need no `sudo`.
