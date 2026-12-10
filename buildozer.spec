
[app]

title = StepTrack
package.name = steptrack
package.domain = org.steptrack

source.dir = .
source.include_exts = py,png,jpg,kv,atlas,wav,json
source.exclude_dirs = tests, bin, .venv, venv, .idea, __pycache__, .github

version = 2.0

requirements = python3,kivy,pyjnius,sqlite3

p4a.branch = develop
p4a.commit = 9205f9f4ba8596f55dd2842750b42f3b5729ca2f

orientation = portrait
fullscreen = 0

android.permissions = ACTIVITY_RECOGNITION

android.api = 35
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.skip_update = True

[buildozer]

log_level = 2
warn_on_root = 1
