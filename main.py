
import os
import math
import json
import wave
import struct
import calendar

from datetime import date, timedelta

from kivy.app import App
from kivy.clock import Clock
from kivy.utils import platform
from kivy.metrics import dp
from kivy.core.window import Window
from kivy.core.audio import SoundLoader
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.uix.widget import Widget
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.textinput import TextInput
from kivy.uix.screenmanager import Screen, ScreenManager

from tracker import StepTracker


BG = (0.035, 0.055, 0.095, 1)
CARD = (0.075, 0.105, 0.16, 1)
ORANGE = (1, 0.46, 0.20, 1)
WHITE = (0.96, 0.97, 1, 1)
GRAY = (0.55, 0.62, 0.72, 1)
GREEN = (0.25, 0.85, 0.55, 1)

Window.clearcolor = BG
Window.softinput_mode = "below_target"

if platform != "android":
    Window.size = (390, 780)


class Panel(BoxLayout):

    def __init__(self, color=CARD, radius=20, **kwargs):
        super().__init__(**kwargs)

        with self.canvas.before:
            Color(*color)
            self.rect = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[dp(radius)]
            )

        self.bind(pos=self.update, size=self.update)

    def update(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size


class ModernButton(Button):

    def __init__(self, color=CARD, **kwargs):
        super().__init__(**kwargs)

        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.color = WHITE
        self.font_size = dp(15)

        with self.canvas.before:
            self.paint = Color(*color)
            self.rect = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[dp(15)]
            )

        self.bind(pos=self.update, size=self.update)

    def update(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size


def label(text="", size=16, color=WHITE,
          height=35, bold=False, wrap=False):

    lbl = Label(
        text=text,
        font_size=dp(size),
        color=color,
        bold=bold,
        halign="center",
        valign="middle",
        shorten=not wrap,
        shorten_from="right",
        size_hint_y=None,
        height=dp(height)
    )
    lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
    return lbl


class ProgressRing(Widget):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.progress = 0
        self.bind(pos=self.draw, size=self.draw)

    def set_progress(self, progress):
        progress = min(1, max(0, progress))

        if progress != self.progress:
            self.progress = progress
            self.draw()

    def draw(self, *args):
        self.canvas.clear()

        cx, cy = self.center
        radius = min(self.width, self.height) * 0.40

        if radius < dp(10):
            return

        colors = [
            (1, 0.20, 0.28),
            (1, 0.45, 0.15),
            (1, 0.85, 0.20),
            (0.25, 0.85, 0.50)
        ]

        with self.canvas:

            Color(0.13, 0.17, 0.24, 1)

            Line(
                circle=(cx, cy, radius),
                width=dp(11)
            )

            for i in range(180):

                t = i / 179
                index = min(int(t * 3), 2)
                mix = t * 3 - index

                rgb = [
                    colors[index][j] +
                    (colors[index + 1][j] -
                     colors[index][j]) * mix
                    for j in range(3)
                ]

                alpha = 1 if t < self.progress else 0.22

                Color(*rgb, alpha)

                a = math.radians(90 - i * 2)
                b = math.radians(88 - i * 2)

                Line(
                    points=[
                        cx + radius * math.cos(a),
                        cy + radius * math.sin(a),
                        cx + radius * math.cos(b),
                        cy + radius * math.sin(b)
                    ],
                    width=dp(11),
                    cap="none"
                )


class BarChart(Widget):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.values = [0] * 7
        self.bind(pos=self.draw, size=self.draw)

    def set_values(self, values):
        if values != self.values:
            self.values = values
            self.draw()

    def draw(self, *args):
        self.canvas.clear()

        if not self.values or self.width <= 0 or self.height <= 0:
            return

        maximum = max(max(self.values), 1)
        spacing = self.width / len(self.values)

        with self.canvas:

            for i in range(5):

                Color(0.16, 0.20, 0.28, 1)

                y = self.y + i * self.height / 5

                Line(
                    points=[self.x, y, self.right, y],
                    width=0.7
                )

            for i, value in enumerate(self.values):

                if value <= 0:
                    continue

                height = (
                    value / maximum *
                    self.height * 0.9
                )

                Color(*ORANGE)

                RoundedRectangle(
                    pos=(
                        self.x + i * spacing + spacing * 0.2,
                        self.y
                    ),
                    size=(spacing * 0.6, height),
                    radius=[dp(4)]
                )


class StepTrack(App):

    def build(self):

        self.title = "StepTrack"

        os.makedirs(self.user_data_dir, exist_ok=True)

        self.profile_path = os.path.join(
            self.user_data_dir, "profile.json"
        )

        self.username = ""
        self.goal = 0
        self.sound_name = "Clopotel"
        self.sound = None
        self.period = "Săptămână"
        self.goal_notified_day = ""
        self._axis_key = None

        self.load_profile()

        self.tracker = StepTracker(
            os.path.join(
                self.user_data_dir, "steps.db"
            ),
            self.on_steps
        )

        self.steps = self.tracker.get_steps()

        self.manager = ScreenManager()

        self.manager.add_widget(self.registration())
        self.manager.add_widget(self.home())
        self.manager.add_widget(self.statistics())
        self.manager.add_widget(self.settings())

        self.manager.current = (
            "home" if self.username else "register"
        )

        Clock.schedule_interval(self.refresh, 2)

        self.refresh()

        return self.manager

    def on_start(self):

        if platform == "android":

            from android.permissions import request_permissions
            from jnius import autoclass

            version = autoclass(
                "android.os.Build$VERSION"
            ).SDK_INT

            if version >= 29:

                request_permissions(
                    ["android.permission.ACTIVITY_RECOGNITION"],
                    self.permission_result
                )

            else:
                self.connect_sensor()

        else:
            self.connect_sensor()

    def permission_result(self, permissions, grants):

        if grants and all(grants):

            Clock.schedule_once(
                lambda dt: self.connect_sensor(), 0
            )

        else:

            Clock.schedule_once(
                lambda dt: self.set_status(
                    "Permisiunea pentru pași a fost refuzată"
                ), 0
            )

    def set_status(self, message):
        self.sensor_status.text = message

    def connect_sensor(self):

        try:
            self.set_status(self.tracker.start())

        except Exception as error:
            print(error)
            self.set_status("Senzor indisponibil")

    def on_pause(self):
        return True

    def on_resume(self):

        if platform == "android" and not self.tracker.is_connected():
            try:
                from android.permissions import check_permission
                from jnius import autoclass

                version = autoclass(
                    "android.os.Build$VERSION"
                ).SDK_INT

                if (
                    version < 29 or
                    check_permission(
                        "android.permission.ACTIVITY_RECOGNITION"
                    )
                ):
                    self.connect_sensor()
            except Exception as error:
                print(error)

        self.refresh()

    def on_stop(self):
        self.tracker.stop()

    def load_profile(self):

        try:
            with open(
                self.profile_path,
                "r",
                encoding="utf-8"
            ) as file:

                data = json.load(file)

            self.username = data.get("name", "")
            self.goal = max(0, int(data.get("goal", 0)))
            self.sound_name = data.get(
                "sound", "Clopotel"
            )
            self.goal_notified_day = data.get(
                "goal_notified_day", ""
            )

        except (OSError, ValueError, TypeError):
            pass

    def save_profile(self):

        with open(
            self.profile_path,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump({
                "name": self.username,
                "goal": self.goal,
                "sound": self.sound_name,
                "goal_notified_day": self.goal_notified_day
            }, file, ensure_ascii=False)

    def layout(self):

        return Panel(
            color=BG,
            radius=0,
            orientation="vertical",
            padding=dp(18),
            spacing=dp(10)
        )

    def navigate(self, name):
        self.manager.current = name
        self.refresh()

    def navigation(self, active):

        nav = Panel(
            size_hint_y=None,
            height=dp(60),
            padding=dp(6),
            spacing=dp(6)
        )

        for title, name in [
            ("Acasă", "home"),
            ("Statistici", "stats"),
            ("Setări", "settings")
        ]:

            button = ModernButton(
                text=title,
                color=ORANGE if name == active else CARD
            )

            button.bind(
                on_release=lambda btn, n=name:
                self.navigate(n)
            )

            nav.add_widget(button)

        return nav

    def registration(self):

        screen = Screen(name="register")
        root = self.layout()

        root.add_widget(Widget())

        root.add_widget(
            label("StepTrack", 40, ORANGE, 65, True)
        )

        root.add_widget(
            label("Bine ai venit!", 28, WHITE, 50, True)
        )

        self.name_input = TextInput(
            hint_text="Numele tău",
            multiline=False,
            size_hint_y=None,
            height=dp(55),
            font_size=dp(18),
            background_normal="",
            background_active="",
            background_color=CARD,
            foreground_color=WHITE,
            hint_text_color=GRAY,
            padding=[dp(12), dp(15)]
        )

        root.add_widget(self.name_input)

        root.add_widget(
            label("Obiectiv personal (opțional)", 15, GRAY)
        )

        self.goal_input = TextInput(
            hint_text="Număr de pași",
            input_filter="int",
            multiline=False,
            size_hint_y=None,
            height=dp(55),
            font_size=dp(18),
            background_normal="",
            background_active="",
            background_color=CARD,
            foreground_color=WHITE,
            hint_text_color=GRAY,
            padding=[dp(12), dp(15)]
        )

        root.add_widget(self.goal_input)

        self.error_label = label("", 14, ORANGE)
        root.add_widget(self.error_label)

        button = ModernButton(
            text="Începe",
            color=ORANGE,
            size_hint_y=None,
            height=dp(55)
        )

        button.bind(on_release=self.register)

        root.add_widget(button)
        root.add_widget(Widget())

        screen.add_widget(root)

        return screen

    def register(self, *args):

        name = self.name_input.text.strip()

        if not name:
            self.error_label.text = "Introdu numele."
            return

        goal_text = self.goal_input.text.strip()

        if goal_text:
            try:
                goal = int(goal_text)
            except ValueError:
                self.error_label.text = (
                    "Obiectiv invalid."
                )
                return

            if goal < 0:
                self.error_label.text = (
                    "Obiectivul trebuie să fie pozitiv."
                )
                return
        else:
            goal = 0

        self.error_label.text = ""
        self.username = name
        self.goal = goal

        self.save_profile()
        self.navigate("home")

    def home(self):

        screen = Screen(name="home")
        root = self.layout()

        root.add_widget(
            label("StepTrack", 24, ORANGE, 40, True)
        )

        self.welcome = label("", 26, WHITE, 45, True)
        root.add_widget(self.welcome)

        self.date_label = label("", 15, GRAY)
        root.add_widget(self.date_label)

        area = Widget()

        self.ring = ProgressRing()

        self.steps_label = Label(
            text="0",
            font_size=dp(55),
            bold=True,
            color=WHITE
        )

        caption = Label(
            text="PAȘI",
            font_size=dp(15),
            color=GRAY
        )

        self.percent = Label(
            text="",
            font_size=dp(16),
            color=GREEN
        )

        for widget in [
            self.ring,
            self.steps_label,
            caption,
            self.percent
        ]:
            area.add_widget(widget)

        def position(*args):

            self.ring.pos = area.pos
            self.ring.size = area.size

            for widget, offset in [
                (self.steps_label, 25),
                (caption, -20),
                (self.percent, -48)
            ]:

                widget.size = (dp(210), dp(65))

                widget.center = (
                    area.center_x,
                    area.center_y + dp(offset)
                )

        area.bind(pos=position, size=position)
        root.add_widget(area)

        self.goal_info = label("", 15, GRAY)
        root.add_widget(self.goal_info)

        metrics = BoxLayout(
            size_hint_y=None,
            height=dp(105),
            spacing=dp(10)
        )

        distance = Panel(
            orientation="vertical",
            padding=dp(10)
        )

        distance.add_widget(
            label("Kilometri", 14, GRAY)
        )

        self.distance_label = label(
            "0.00", 28, WHITE, 45, True
        )

        distance.add_widget(self.distance_label)

        history = Panel(
            orientation="vertical",
            padding=dp(10)
        )

        history.add_widget(
            label("Zile înregistrate", 14, GRAY)
        )

        self.days_label = label(
            "0", 28, WHITE, 45, True
        )

        history.add_widget(self.days_label)

        metrics.add_widget(distance)
        metrics.add_widget(history)

        root.add_widget(metrics)

        self.sensor_status = label(
            "Conectare senzor...", 12, GRAY, wrap=True
        )

        root.add_widget(self.sensor_status)
        root.add_widget(self.navigation("home"))

        screen.add_widget(root)

        return screen

    def statistics(self):

        screen = Screen(name="stats")
        root = self.layout()

        root.add_widget(
            label("StepTrack", 24, ORANGE, 40, True)
        )

        root.add_widget(
            label("Statistici", 30, WHITE, 50, True)
        )

        tabs = BoxLayout(
            size_hint_y=None,
            height=dp(48),
            spacing=dp(8)
        )

        self.tabs = {}

        for period in ["Zi", "Săptămână", "Lună"]:

            button = ModernButton(text=period)

            button.bind(
                on_release=lambda btn, p=period:
                self.change_period(p)
            )

            self.tabs[period] = button
            tabs.add_widget(button)

        root.add_widget(tabs)

        self.period_info = label("", 14, GRAY)
        root.add_widget(self.period_info)

        chart_panel = Panel(
            orientation="vertical",
            padding=dp(15)
        )

        self.chart = BarChart()
        chart_panel.add_widget(self.chart)

        self.chart_axis = BoxLayout(
            size_hint_y=None,
            height=dp(24)
        )
        chart_panel.add_widget(self.chart_axis)

        root.add_widget(chart_panel)

        for title, attr in [
            ("Total pași", "total_label"),
            ("Media zilnică", "average_label")
        ]:

            panel = Panel(
                orientation="vertical",
                size_hint_y=None,
                height=dp(85),
                padding=dp(5)
            )

            panel.add_widget(label(title, 14, GRAY))

            value = label("0", 27, WHITE, 40, True)

            setattr(self, attr, value)
            panel.add_widget(value)
            root.add_widget(panel)

        root.add_widget(self.navigation("stats"))

        screen.add_widget(root)

        return screen

    def change_period(self, period):
        self.period = period
        self.update_chart()

    def update_chart(self):

        today = date.today()

        if self.period == "Zi":

            days = [today]
            captions = ["Astăzi"]
            description = today.strftime("%d.%m.%Y")

        elif self.period == "Săptămână":

            monday = today - timedelta(
                days=today.weekday()
            )

            days = [
                monday + timedelta(days=i)
                for i in range(7)
            ]

            captions = ["L", "Ma", "Mi", "J", "V", "S", "D"]
            description = "Săptămâna curentă"

        else:

            count = calendar.monthrange(
                today.year, today.month
            )[1]

            days = [
                date(today.year, today.month, i)
                for i in range(1, count + 1)
            ]

            captions = [
                str(day.day)
                if day.day in (1, 7, 14, 21, 28) else ""
                for day in days
            ]
            description = today.strftime("%m.%Y")

        steps_map = self.tracker.get_steps_map(
            days[0].isoformat(), days[-1].isoformat()
        )

        values = [
            steps_map.get(day.isoformat(), 0)
            if day <= today else 0
            for day in days
        ]

        elapsed = max(
            1, sum(day <= today for day in days)
        )

        self.chart.set_values(values)

        axis_key = (self.period, len(days))
        if axis_key != self._axis_key:
            self._axis_key = axis_key
            self.chart_axis.clear_widgets()
            for text in captions:
                self.chart_axis.add_widget(
                    Label(
                        text=text,
                        font_size=dp(11),
                        color=GRAY
                    )
                )

        self.period_info.text = description

        self.total_label.text = str(sum(values))

        self.average_label.text = str(
            round(sum(values) / elapsed)
        )

        for name, button in self.tabs.items():

            button.paint.rgba = (
                ORANGE if name == self.period else CARD
            )

    def settings(self):

        screen = Screen(name="settings")
        root = self.layout()

        root.add_widget(
            label("StepTrack", 24, ORANGE, 40, True)
        )

        root.add_widget(
            label("Setări", 30, WHITE, 50, True)
        )

        goal_card = Panel(
            orientation="vertical",
            size_hint_y=None,
            height=dp(125),
            padding=dp(12)
        )

        goal_card.add_widget(
            label("Obiectiv personal", 16, GRAY)
        )

        row = BoxLayout(spacing=dp(10))

        minus = ModernButton(
            text="-", color=ORANGE,
            size_hint_x=0.25
        )

        plus = ModernButton(
            text="+", color=ORANGE,
            size_hint_x=0.25
        )

        minus.bind(
            on_release=lambda btn: self.change_goal(-500)
        )

        plus.bind(
            on_release=lambda btn: self.change_goal(500)
        )

        self.goal_label = Label(
            text="0",
            font_size=dp(28),
            color=WHITE,
            bold=True
        )

        row.add_widget(minus)
        row.add_widget(self.goal_label)
        row.add_widget(plus)

        goal_card.add_widget(row)
        root.add_widget(goal_card)

        root.add_widget(
            label("Sunet preferat", 19, WHITE, 45, True)
        )

        self.sound_buttons = {}

        for key, title in [
            ("Clopotel", "Clopoțel cristalin"),
            ("Pian", "Melodie de pian"),
            ("Pasari", "Ciripit de păsări")
        ]:

            button = ModernButton(
                text=title,
                size_hint_y=None,
                height=dp(55)
            )

            button.bind(
                on_release=lambda btn, n=key:
                self.choose_sound(n)
            )

            self.sound_buttons[key] = button
            root.add_widget(button)

        root.add_widget(
            label(
                "Apasă pentru a asculta sunetul.",
                13, GRAY
            )
        )

        root.add_widget(Widget())

        root.add_widget(
            label("StepTrack 2.0", 13, GRAY)
        )

        root.add_widget(self.navigation("settings"))

        screen.add_widget(root)

        return screen

    def change_goal(self, amount):

        self.goal = max(0, self.goal + amount)
        self.save_profile()
        self.refresh()

    def choose_sound(self, name):

        self.sound_name = name

        self.save_profile()
        self.refresh()
        self.play_sound(name)

    def play_sound(self, name):

        if self.sound:
            try:
                self.sound.stop()
                self.sound.unload()
            except Exception:
                pass
            self.sound = None

        path = os.path.join(
            self.user_data_dir, name + "_v2.wav"
        )

        if not os.path.exists(path):
            rate = 22050
            samples = bytearray()

            def append(value):

                value = max(-32767, min(32767, int(value)))
                samples.extend(struct.pack("<h", value))

            if name == "Clopotel":

                for i in range(int(rate * 1.5)):

                    t = i / rate

                    signal = (
                        math.sin(2 * math.pi * 880 * t)
                        + 0.4 * math.sin(
                            2 * math.pi * 2112 * t
                        )
                        + 0.2 * math.sin(
                            2 * math.pi * 3168 * t
                        )
                    )

                    append(
                        8000 * signal *
                        math.exp(-3.5 * t) *
                        min(1, t * 200)
                    )

            elif name == "Pian":

                for frequency in [523, 659, 784, 1047]:

                    for i in range(int(rate * 0.35)):

                        t = i / rate

                        signal = (
                            math.sin(
                                2 * math.pi * frequency * t
                            )
                            + 0.25 * math.sin(
                                4 * math.pi * frequency * t
                            )
                        )

                        append(
                            9000 * signal *
                            math.exp(-7 * t) *
                            min(1, t * 200)
                        )

            else:

                for chirp in range(4):

                    for i in range(int(rate * 0.18)):

                        t = i / rate

                        phase = 2 * math.pi * (
                            1500 * t + 3500 * t * t
                        )

                        envelope = math.sin(
                            math.pi * t / 0.18
                        )

                        append(
                            7000 * math.sin(phase) * envelope
                        )

                    for i in range(int(rate * 0.12)):
                        append(0)

            with wave.open(path, "wb") as audio:

                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(rate)
                audio.writeframes(samples)

        try:
            self.sound = SoundLoader.load(path)

            if self.sound:
                self.sound.play()
        except Exception as error:
            print(error)

    def on_steps(self, steps):

        self.steps = steps
        self.refresh()

    def refresh(self, *args):

        self.steps = self.tracker.get_steps()

        self.welcome.text = f"Bună, {self.username}!"

        self.date_label.text = date.today().strftime(
            "%d.%m.%Y"
        )

        self.steps_label.text = str(self.steps)

        progress = (
            self.steps / self.goal
            if self.goal > 0 else 0
        )

        self.ring.set_progress(progress)

        self.percent.text = (
            f"{progress * 100:.0f}%"
            if self.goal > 0 else ""
        )

        self.goal_info.text = (
            f"Obiectiv: {self.goal} pași"
            if self.goal else "Activitate zilnică"
        )

        self.distance_label.text = (
            f"{self.steps * 0.0007:.2f}"
        )

        self.days_label.text = str(
            self.tracker.get_active_days()
        )

        self.goal_label.text = str(self.goal)

        for name, button in self.sound_buttons.items():

            button.paint.rgba = (
                ORANGE
                if name == self.sound_name else CARD
            )

        today_iso = date.today().isoformat()
        if self.username and self.goal > 0:
            if self.steps >= self.goal:
                if self.goal_notified_day != today_iso:
                    self.goal_notified_day = today_iso
                    self.save_profile()
                    self.play_sound(self.sound_name)
            elif self.goal_notified_day == today_iso:
                self.goal_notified_day = ""
                self.save_profile()

        if self.manager.current == "stats":
            self.update_chart()


if __name__ == "__main__":
    StepTrack().run()
