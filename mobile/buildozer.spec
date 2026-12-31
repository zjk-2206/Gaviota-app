[app]
title = Gaviota
package.name = gaviota
package.domain = org.gaviota
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,ttf
version = 0.1.0

requirements = python3,kivy==2.3.0,numpy,pillow
orientation = portrait
fullscreen = 0

icon.filename = %(source.dir)s/assets/logo.png
presplash.filename = %(source.dir)s/assets/logo.png

android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE,READ_MEDIA_IMAGES
android.api = 33
android.minapi = 24
android.archs = arm64-v8a
android.allow_backup = True
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
