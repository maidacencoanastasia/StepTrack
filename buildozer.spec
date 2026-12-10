
[app]

title = StepTrack
package.name = steptrack
package.domain = org.steptrack

source.dir = .
source.include_exts = py,png,jpg,kv,atlas,wav,json
source.exclude_dirs = tests, bin, .venv, venv, .idea, __pycache__, .github

version = 2.0

requirements = python3,kivy,pyjnius,sqlite3

orientation = portrait
fullscreen = 0

android.permissions = ACTIVITY_RECOGNITION

android.api = 35
android.minapi = 23
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.skip_update = True

[buildozer]

log_level = 2
warn_on_root = 1
