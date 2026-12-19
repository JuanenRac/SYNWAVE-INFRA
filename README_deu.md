<p align="center">
  <img src="images/SYNWAVE_BANNER.svg" alt="SYNWAVE-INFRA banner" width="100%">
</p>

# SYNWAVE-INFRA

<p align="center">
  <a href="README.md">English</a> |
  <a href="README_spa.md">Español</a> |
  <b>Deutsch</b> |
  <a href="README_fra.md">Français</a> |
  <a href="README_ita.md">Italiano</a> |
  <a href="README_jpn.md">日本語</a> |
  <a href="README_zho.md">简体中文</a> |
  <a href="README_por.md">Português</a>
</p>

**Auslieferung: Paketierung, Signierung, Komponentenlisten, Bereitstellung und Rücknahme.**

<p align="center">
  <img src="https://img.shields.io/badge/License-GPL%203.0--or--later-D90429.svg" alt="GPL-3.0-or-later">
  <img src="https://img.shields.io/badge/Language-CI/CD-5E656E.svg" alt="Language: CI/CD">
  <img src="https://img.shields.io/badge/Version-0.0.1-D90429.svg" alt="Version: 0.0.1">
  <img src="https://img.shields.io/badge/Maturity-scaffolding-0B0B0D.svg" alt="Maturity: scaffolding">
</p>

---

**Ehrlicher Stand:** Dieses Repository ist ein Grundgerüst. Umgesetzt ist nur, was unten aufgeführt ist, und nichts lief auf echter SYNWAVE-Hardware.

---

## 📋 Auf einen Blick

| | |
|---|---|
| Version | `0.0.1` |
| Reifegrad | Grundgerüst |
| Technik | Python, GitHub Actions |
| Ziel | Build- und Release-Kette |
| Lizenz | GPL-3.0-or-later |

## 📡 Worum es geht

Auslieferung: Paketierung, Signierung, Komponentenlisten, Bereitstellung und Rücknahme.

SYNWAVE ist ein Projekt für einen digitalen FM- (87-108 MHz) und DAB-Sender und -Steuersender (174-230 MHz) mit HF-Kleinsignalausgang für externe Verstärker. Es sind Entwurfsziele, keine Messwerte.

## 🧩 Architektur

<p align="center">
  <img src="images/architecture.svg" alt="Architektur" width="100%">
</p>

Es dient allen Repositorys und wird zur Laufzeit nie benötigt. Signaturschlüssel liegen nie in einem Repository.

## 🔧 Was heute vorhanden ist

Ein Werkzeug, das die SHA-256-Liste der Dateien eines Pakets schreibt und prüft, mit Tests. Signiert wird noch nichts.

## 📊 Projektstatus

| Punkt | Stand |
|---|---|
| Grundgerüst, Tests und CI | 🟡 |
| Funktionen | 💡 |
| Prüfung auf echter Hardware | 🔴 |

🟡 begonnen, 💡 geplant, 🔴 nicht erfolgt.

## 📂 Aufbau des Repositorys

```text
SYNWAVE-INFRA/
├── .github/
│       # Workflows und Vorlagen
├── docs/
│       # Dokumentation und Grafikquellen
├── images/
│       # Banner, Symbol und Grafiken
├── scripts/
│       # Skripte
├── secrets/
│       # Lokale Geheimnisse, nie versioniert
├── tests/
│       # Tests
├── tools/
│       # Werkzeuge und Prüfskript
├── README.md, README_deu.md, README_fra.md, README_ita.md
│   README_jpn.md, README_por.md, README_spa.md, README_zho.md
│       # Dieses Dokument in acht Sprachen
├── CODE_OF_CONDUCT.md, CONTRIBUTING.md, SECURITY.md
│   SUPPORT.md
│       # Mitarbeit, Verhalten, Sicherheit und Support
├── .gitattributes, .gitignore
│       # Git-Einstellungen
├── build-test.bat, build-test.sh, build.bat, build.sh
│   test.bat, test.sh
│       # Startskripte für Bauen, Testen und Ausführen
├── CHANGELOG.md
│       # Änderungsverlauf
├── LICENSE
│       # Lizenztext
└── synwave.project.json
        # Projektmanifest
```

<p align="center">
  <img src="images/repository-structure.svg" alt="Aufbau des Repositorys" width="100%">
</p>

## 🚀 Erste Schritte

Prüfen Sie das Repository, dann bauen und testen Sie es. Builds laufen auch in GitHub Actions.

```bash
python tools/synwave_ci_validate.py
python -m compileall -q tools tests
python -m unittest discover -s tests -v
```

## 🛡️ Sicherheit

Standardmäßig wird nichts gesendet. Scharfschalten ist vom Konfigurieren getrennt, die unabhängige Hardware-HF-Sperre hat das letzte Wort, und ein veralteter oder fehlender Wert ist unbekannt, nie gültig. Senden erfordert in den meisten Ländern eine Lizenz.

## 🔗 Verwandte Repositorys

[SYNWAVE-CORE](https://github.com/JuanenRac/SYNWAVE-CORE), [SYNWAVE-DOCS](https://github.com/JuanenRac/SYNWAVE-DOCS), [SYNWAVE-SERVER](https://github.com/JuanenRac/SYNWAVE-SERVER), [SYNWAVE-STUDIO](https://github.com/JuanenRac/SYNWAVE-STUDIO), [SYNWAVE-HMI](https://github.com/JuanenRac/SYNWAVE-HMI), [SYNWAVE-ANDROID](https://github.com/JuanenRac/SYNWAVE-ANDROID), [SYNWAVE-WATCH-ANDROID](https://github.com/JuanenRac/SYNWAVE-WATCH-ANDROID), [SYNWAVE-MEDIA](https://github.com/JuanenRac/SYNWAVE-MEDIA), [SYNWAVE-ENCODER](https://github.com/JuanenRac/SYNWAVE-ENCODER), [SYNWAVE-MUX](https://github.com/JuanenRac/SYNWAVE-MUX), [SYNWAVE-BROADCAST](https://github.com/JuanenRac/SYNWAVE-BROADCAST), [SYNWAVE-CONTROL](https://github.com/JuanenRac/SYNWAVE-CONTROL), [SYNWAVE-FPGA](https://github.com/JuanenRac/SYNWAVE-FPGA), [SYNWAVE-RF](https://github.com/JuanenRac/SYNWAVE-RF), [SYNWAVE-RF-ANALYZER](https://github.com/JuanenRac/SYNWAVE-RF-ANALYZER), [SYNWAVE-HARDWARE](https://github.com/JuanenRac/SYNWAVE-HARDWARE), [SYNWAVE-PA](https://github.com/JuanenRac/SYNWAVE-PA), [SYNWAVE-POWER](https://github.com/JuanenRac/SYNWAVE-POWER), [SYNWAVE-FIRMWARE](https://github.com/JuanenRac/SYNWAVE-FIRMWARE), [SYNWAVE-OS](https://github.com/JuanenRac/SYNWAVE-OS), [SYNWAVE-TOOLS](https://github.com/JuanenRac/SYNWAVE-TOOLS), [SYNWAVE-TEST](https://github.com/JuanenRac/SYNWAVE-TEST), [SYNWAVE-SDK](https://github.com/JuanenRac/SYNWAVE-SDK), [SYNWAVE-UPDATER](https://github.com/JuanenRac/SYNWAVE-UPDATER)

## 📄 Lizenz

Siehe [LICENSE](LICENSE) (GPL-3.0-or-later).
