# Experimental German invocation: hörspiel kiste

**Do not install this branch on a stock Music Assistant server.**

The German interaction model uses `hörspiel kiste`. Other locales retain
`music assistant`. The bridge setup wizard imports the bundled model; manual
changes in the Alexa Developer Console are overwritten on the next deployment.

Before deploying this model, the Music Assistant server's Alexa provider must
also use the new invocation. In
`music_assistant/providers/alexa/__init__.py`, change:

```diff
-    "play_audio_de-DE": "sag music assistant spiele audio",
+    "play_audio_de-DE": "sag hörspiel kiste spiele audio",
```

This is a Music Assistant server change, not an add-on environment variable.
Configure the Alexa provider for German (de-DE). Verify that the command
reaches the skill from Music Assistant on every target Echo, including
non-display devices. This branch does not patch or deploy the server.

After updating the server provider, deploy the skill's German model through
the bridge setup wizard, or save and build it in the Alexa Developer Console.
Amazon must accept the new invocation name. Example voice command:

> Alexa, sage Hörspiel Kiste, spiele das Hörspiel Welt der Piraten.

Rollback: restore the stock server provider command and redeploy the normal
German interaction model with `music assistant`. No new skill or device
mapping is needed merely to change the invocation name.
