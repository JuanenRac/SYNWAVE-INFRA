# SYNWAVE-INFRA tests

```bash
python -m unittest discover -s tests -v
```

| Files | What they cover |
|---|---|
| `test_checksums*.py` | checksum list: format, wrong, missing and duplicated entries |
| `test_sbom.py` | component list from a made-up project |
| `test_sign_release.py` | refusals and clean-up of the signing step, with doubles |
| `test_doctor.py` | the health check on made-up install trees and a local stand-in server; the certificate tests need `openssl`, the file mode tests a POSIX system |
| `test_backup_machine.py` | backup, plan, restore, and refusal of unsafe or altered archives |

Not covered: a real installed machine, a real GitHub download and a real release key.
