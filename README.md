# Music Assistant Alexa Skill – persönlicher Fork

Dieser Fork erweitert den offiziellen Alexa-Skill für eine deutschsprachige Mehr-Echo-Installation mit Home Assistant und Music Assistant.

## Enthaltene Erweiterungen

- **Hörspiel bitte**: freie Hörspielsuche mit Zwei-Schritt-Dialog
- **Musik bitte**: freie Musiksuche nach Titel, Interpret, Album, Genre oder Playlist
- **Vorschläge bitte**: bis zu drei persönliche Hörspielvorschläge
- Auswahl aus mehreren Treffern per Titel, Teil des Titels oder Nummer
- Suche über Hörspiel-Titel **und** Autor/Reihe, z. B. „Was ist was Eulen“
- Optionale Zuordnung von Echo → Music-Assistant-Player → Music-Assistant-Benutzer
- getrennte Benutzerkontexte für Familienprofile; mit Deezer Family getestet
- Echo-Show-Metadaten und die übrigen Funktionen des ursprünglichen Projekts

Die kurzen Befehle wie **Hörspiel bitte**, **Musik bitte** und **Vorschläge bitte** werden als Alexa-Routinen eingerichtet. Der Skill selbst bleibt mit seinem normalen Aufrufnamen kompatibel.

## Verwendung

Für Home Assistant wird das begleitende Test-Add-on aus dem [Fork der Alexa-API](https://github.com/derlbear/music-assistant-alexa-api) verwendet. Die Einrichtung erfolgt anschließend über Home-Assistant-Ingress und die dortige Skill-Konfiguration.

Der Fork ist für die persönliche Nutzung und Erprobung gedacht. Änderungen können vom Original abweichen; die allgemeinen Verbesserungen werden, soweit sinnvoll, als optionale Pull Requests an den Maintainer vorgeschlagen.

## Originalprojekt

[Tim Laings offizielles Repository](https://github.com/timlaing/music-assistant-alexa-skill)
