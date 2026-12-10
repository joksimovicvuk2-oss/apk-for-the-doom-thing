[app]
title = Doom Audio Player
package.name = doomaudioplayer
package.domain = org.doomaudio
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,mp3,m4a
version = 1.0.0

requirements = python3,kivy==2.3.0,yt-dlp,certifi,urllib3,idna,charset-normalizer,requests

orientation = portrait
fullscreen = 0

android.permissions = INTERNET,ACCESS_NETWORK_STATE
android.api = 33
android.minapi = 21
android.ndk = 25b
android.archs = arm64-v8a
android.allow_backup = True
android.accept_sdk_license = True
p4a.branch = develop

[buildozer]
log_level = 2
warn_on_root = 0
