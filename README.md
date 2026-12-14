# XRechnung und ZUGFeRD in CI prüfen

[English below](#english)

Diese GitHub Action prüft die E-Rechnungen, die Ihre Software erzeugt, bei jedem Push mit den
offiziellen Prüfregeln der KoSIT: XRechnung (UBL und CII) und ZUGFeRD/Factur-X (die XML im PDF).
Ist eine Rechnung ungültig, schlägt der Build fehl, und Sie sehen im Job-Summary, welche Regel
verletzt ist und was sie bedeutet.

Kostenlos und quelloffen, von [Rechnung passt](https://rechnungpasst.de/?von=github-action).
Ihre Rechnungen verlassen Ihren Runner nicht: Die Prüfung läuft vollständig im Job.

## Schnellstart

```yaml
- uses: actions/checkout@v4
# … Ihre Software erzeugt hier ihre Beispielrechnungen …
- uses: IslamelGebaly/xrechnung-action@v1
  with:
    files: |
      build/rechnungen/**/*.xml
      build/rechnungen/**/*.pdf
```

Ein vollständiger Workflow liegt in [`examples/e-rechnungen-pruefen.yml`](examples/e-rechnungen-pruefen.yml).

## Was geprüft wird

| | |
|---|---|
| Prüfwerkzeug | [KoSIT-Validator](https://github.com/itplr-kosit/validator) 1.6.3 |
| Regelwerk | [XRechnung-Konfiguration](https://github.com/itplr-kosit/validator-configuration-xrechnung) v2026-08-31: XRechnung 3.0.2 und EN 16931 (CEN-Regeln 1.3.16) |
| XRechnung | UBL Invoice, UBL CreditNote und CII, auch Extension und CVD |
| ZUGFeRD / Factur-X | die eingebettete XML in den Profilen EN 16931 (COMFORT) und XRECHNUNG |
| Nicht abgedeckt | ZUGFeRD MINIMUM, BASIC WL, BASIC und EXTENDED (dafür gibt es keine KoSIT-Regeln), ZUGFeRD 1.0, die PDF/A-3-Prüfung des PDFs |

Das Ergebnis ist das Urteil des KoSIT-Validators. Die PDF/A-3-Prüfung und die ZUGFeRD-Regeln
für alle Profile bekommen Sie kostenlos im Browser unter
[rechnungpasst.de/zugferd-pruefen](https://rechnungpasst.de/zugferd-pruefen?von=github-action).

Validator und Regelwerk lädt die Action beim ersten Lauf von Maven Central und GitHub herunter
und prüft dabei ihre SHA-256-Prüfsummen. Dafür ist Java 11 oder neuer nötig; fehlt es auf dem
Runner, installiert die Action Temurin 21.

## Eingaben

| Eingabe | Standard | Bedeutung |
|---|---|---|
| `files` | (Pflicht) | Glob-Muster, eines pro Zeile, für XML- und PDF-Dateien. `**` geht über Unterordner. |
| `fail-on` | `error` | `error`: Fehler, wenn eine Rechnung abgelehnt wird. `warning`: auch bei Warnungen. `never`: nur berichten. |
| `fail-on-unsupported` | `true` | Fehler, wenn eine Rechnung zu keinem Regelwerk passt (z. B. ZUGFeRD BASIC). `false` macht daraus eine Warnung. |
| `language` | `de` | Sprache von Job-Summary und Hinweisen: `de` oder `en`. |
| `report-dir` | Ordner in `RUNNER_TEMP` | Ziel für die KoSIT-Prüfberichte (XML und HTML), einer pro Rechnung. |
| `java-version` | `21` | Java-Version, die installiert wird, falls keine Java 11+ vorhanden ist. |

Findet ein Muster keine Datei, gibt es eine Warnung. Findet keines etwas, schlägt der Schritt fehl,
damit ein falscher Pfad nicht unbemerkt bleibt.

## Ausgaben

`checked`, `passed`, `failed`, `warnings` (Anzahlen) und `report-dir` (Ordner mit den Prüfberichten).
Mit `actions/upload-artifact` heben Sie die HTML-Berichte auf, siehe Beispiel-Workflow.

## Runner

Getestet auf Linux; der Selbsttest dieses Repositorys läuft auf `ubuntu-latest` und `macos-latest`.
Windows-Runner sind ungetestet. Lokal ohne GitHub ausprobieren:
`bash test/run-local.sh 'test/invoices/**/*.xml'` (braucht bash, Python 3 und Java 11+).

## Wenn Sie Rechnungssoftware herstellen

Mit jedem neuen Regelwerk können Rechnungen, die heute gültig sind, morgen abgelehnt werden, als
Nächstes mit XRechnung 4.0. Im
[Pilot für Hersteller von Rechnungssoftware](https://rechnungpasst.de/entwickler?von=github-action)
prüfen wir die Beispielrechnungen Ihrer Software gegen jede neue Regelwerk-Version und schicken
Ihnen einen Bericht, bevor Ihre Kunden es merken.

## Lizenz

Apache License 2.0, siehe [LICENSE](LICENSE). Herkunft und Lizenzen von Validator, Regelwerk und
Testrechnungen stehen in [NOTICE](NOTICE). Rechnung passt ist ein unabhängiges Projekt und nicht
mit der KoSIT verbunden.

---

<a id="english"></a>

# Check XRechnung and ZUGFeRD invoices in CI

This GitHub Action checks the e-invoices your software produces on every push, with the official
KoSIT rules used in Germany: XRechnung (UBL and CII) and ZUGFeRD/Factur-X (the XML inside the PDF).
When an invoice is invalid, the build fails and the job summary shows which rule it breaks and
what that rule means.

Free and open source, by [Rechnung passt](https://rechnungpasst.de/?von=github-action).
Your invoices never leave your runner: the check runs entirely inside the job.

## Quick start

```yaml
- uses: actions/checkout@v4
# … your software writes its sample invoices here …
- uses: IslamelGebaly/xrechnung-action@v1
  with:
    files: |
      build/invoices/**/*.xml
      build/invoices/**/*.pdf
    language: en
```

A full workflow is in [`examples/e-rechnungen-pruefen.yml`](examples/e-rechnungen-pruefen.yml).

## What is checked

- Tool: [KoSIT validator](https://github.com/itplr-kosit/validator) 1.6.3.
- Rules: [XRechnung configuration](https://github.com/itplr-kosit/validator-configuration-xrechnung)
  v2026-08-31, covering XRechnung 3.0.2 and EN 16931 (CEN rules 1.3.16).
- XRechnung: UBL Invoice, UBL CreditNote and CII, including Extension and CVD.
- ZUGFeRD / Factur-X: the embedded XML in the EN 16931 (COMFORT) and XRECHNUNG profiles.
- Not covered: ZUGFeRD MINIMUM, BASIC WL, BASIC and EXTENDED (KoSIT has no rules for them),
  ZUGFeRD 1.0, and PDF/A-3 checks of the PDF itself. For those, use the free browser check at
  [rechnungpasst.de/zugferd-pruefen](https://rechnungpasst.de/zugferd-pruefen?von=github-action).

The verdict is the KoSIT validator's. On its first run the Action downloads the validator and the
rule set from Maven Central and GitHub and verifies their SHA-256 checksums. It needs Java 11 or
later and installs Temurin 21 when the runner has none.

## Inputs

| Input | Default | Meaning |
|---|---|---|
| `files` | (required) | Glob patterns, one per line, for XML and PDF files. `**` matches subfolders. |
| `fail-on` | `error` | `error`: fail when an invoice is rejected. `warning`: also on warnings. `never`: report only. |
| `fail-on-unsupported` | `true` | Fail when an invoice matches no rule set (e.g. ZUGFeRD BASIC). `false` turns this into a warning. |
| `language` | `de` | Language of the job summary and annotations: `de` or `en`. |
| `report-dir` | folder in `RUNNER_TEMP` | Where the KoSIT reports (XML and HTML) go, one per invoice. |
| `java-version` | `21` | Java version to install when no Java 11+ is present. |

A pattern that matches nothing gives a warning; if no pattern matches anything, the step fails so a
wrong path does not go unnoticed.

## Outputs

`checked`, `passed`, `failed`, `warnings` (counts) and `report-dir` (folder with the reports).

## If you make invoicing software

Each new rule set can turn today's valid invoices into tomorrow's rejected ones, next with
XRechnung 4.0. In the
[pilot for invoicing software makers](https://rechnungpasst.de/entwickler?von=github-action)
we check your software's sample invoices against every new rule set version and send you a report
before your customers notice (in German).

## Licence

Apache License 2.0, see [LICENSE](LICENSE). Sources and licences of the validator, the rule set and
the test invoices are in [NOTICE](NOTICE). Rechnung passt is an independent project and not
affiliated with KoSIT.
