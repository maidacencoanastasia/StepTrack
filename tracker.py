
import sqlite3

from datetime import date
from kivy.utils import platform
from kivy.clock import Clock


class StepTracker:

    def __init__(self, path, callback):

        self.callback = callback
        self.db = sqlite3.connect(path)

        self.previous = None
        self.manager = None
        self.listener = None

        self.db.execute("""
            CREATE TABLE IF NOT EXISTS history (
                day TEXT PRIMARY KEY,
                steps INTEGER NOT NULL DEFAULT 0
            )
        """)

        self.db.execute("""
            CREATE TABLE IF NOT EXISTS state (
                key TEXT PRIMARY KEY,
                value INTEGER NOT NULL
            )
        """)

        self.db.commit()

        row = self.db.execute(
            "SELECT value FROM state WHERE key = 'last_sensor'"
        ).fetchone()
        self.previous = row[0] if row else None

    def _save_previous(self, value):

        self.previous = value

        self.db.execute(
            "INSERT OR REPLACE INTO state (key, value) VALUES ('last_sensor', ?)",
            (value,)
        )
        self.db.commit()

    def today(self):

        return date.today().isoformat()

    def get_steps(self, day=None):

        day = day or self.today()

        row = self.db.execute(
            "SELECT steps FROM history WHERE day = ?",
            (day,)
        ).fetchone()

        return row[0] if row else 0

    def get_steps_map(self, start_day, end_day):

        rows = self.db.execute(
            "SELECT day, steps FROM history WHERE day BETWEEN ? AND ?",
            (start_day, end_day)
        ).fetchall()

        return dict(rows)

    def get_active_days(self):

        row = self.db.execute(
            "SELECT COUNT(*) FROM history WHERE steps > 0"
        ).fetchone()

        return row[0] if row else 0

    def is_connected(self):

        return self.listener is not None

    def add_steps(self, amount):

        day = self.today()

        self.db.execute(
            "INSERT OR IGNORE INTO history VALUES (?, 0)",
            (day,)
        )

        self.db.execute(
            "UPDATE history SET steps = steps + ? WHERE day = ?",
            (amount, day)
        )

        self.db.commit()

        self.callback(self.get_steps())

    def process_sensor(self, value):

        if self.previous is None:

            self._save_previous(value)
            return

        difference = value - self.previous

        if difference > 0:

            self._save_previous(value)
            self.add_steps(difference)

        elif value != self.previous:

            # Sensor counter reset (e.g. device reboot)
            self._save_previous(value)

    def start(self):

        if platform != "android":

            return "Mod desktop: senzor indisponibil"

        if self.listener is not None:

            return "Senzor conectat"

        import jnius

        autoclass = jnius.autoclass
        PythonJavaClass = jnius.PythonJavaClass
        java_method = jnius.java_method

        tracker = self

        class SensorListener(PythonJavaClass):

            __javainterfaces__ = [
                "android/hardware/SensorEventListener"
            ]

            __javacontext__ = "app"

            @java_method("(Landroid/hardware/SensorEvent;)V")
            def onSensorChanged(self, event):

                value = int(event.values[0])

                Clock.schedule_once(
                    lambda dt: tracker.process_sensor(value),
                    0
                )

            @java_method("(Landroid/hardware/Sensor;I)V")
            def onAccuracyChanged(self, sensor, accuracy):

                pass

        Activity = autoclass(
            "org.kivy.android.PythonActivity"
        )

        Context = autoclass(
            "android.content.Context"
        )

        Sensor = autoclass(
            "android.hardware.Sensor"
        )

        SensorManager = autoclass(
            "android.hardware.SensorManager"
        )

        activity = Activity.mActivity

        self.manager = activity.getSystemService(
            Context.SENSOR_SERVICE
        )

        if self.manager is None:

            return "Senzor indisponibil"

        sensor = self.manager.getDefaultSensor(
            Sensor.TYPE_STEP_COUNTER
        )

        if sensor is None:

            return "Telefonul nu are senzor de pași"

        self.listener = SensorListener()

        registered = self.manager.registerListener(
            self.listener,
            sensor,
            SensorManager.SENSOR_DELAY_NORMAL
        )

        if registered:

            return "Senzor conectat"

        self.listener = None

        return "Senzorul nu a putut fi conectat"

    def stop(self):

        if self.manager and self.listener:

            self.manager.unregisterListener(
                self.listener
            )

        self.listener = None
