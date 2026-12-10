[app]
title = Doom Audio Player
package.name = doomaudioplayer
android.build_tools_version = 34.0.0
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
android.archs = arm64-v8a,armeabi-v7a
android.allow_backup = True
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 0
