# Filament page of the touch screen (replaces KlipperScreen's extrude panel)
#
# Copyright (C) 2026  Nimrasol
#
# This file may be distributed under the terms of the GNU GPLv3 license.
#
# One column per nozzle: heat it (the tile of the home page and the material
# presets), then unload or load by a fixed distance, or for as long as the
# button is held.
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

from . import style
from .feed import Feed
from .service import (HEATERS, HeaterPage, TargetEdit, container,
                      heater_tile, max_target, nozzle_ready, preset_button,
                      presets, set_ready, set_target, show_heater,
                      kept_targets)

# KlipperScreen lists only Klipper's own filament sensor types
FILAMENT_SENSOR = "snapmaker_j1_filament_sensor "
HOLD = "hold"
DISTANCES = (5, 10, 15, 25, HOLD)
SPEEDS = (1, 10)
# How often a held button is looked at (ms)
POLL_MS = 50


class Panel(HeaterPage):
    def __init__(self, screen, title):
        super().__init__(screen, title or _("Filament"))
        self.columns = {}
        # The held button and its feed (None until the nozzle is in place)
        self.held = self.feed = None
        gap = self._gtk.font_size // 2
        width = int((self._gtk.content_width - 2 * gap) / 2)
        self.page = Gtk.Box(spacing=gap, margin_bottom=gap // 2)
        for heater, name, _default, tool in HEATERS:
            if tool is not None:
                self.page.pack_start(container(
                    self._column(heater, _(name), tool, width, gap), width),
                    False, False, 0)
        self.edit = TargetEdit(self, width, width, gap, self._keypad_ok,
                               self._keypad_close)
        self.content.add(self.page)

    def _column(self, heater, name, tool, width, gap):
        font = self._gtk.font_size
        column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                         spacing=gap // 2, margin=gap // 2)

        def add(widget, height):
            # A row of fixed height; Unload and Load get the rest
            widget.set_vexpand(False)
            widget.set_size_request(-1, int(font * height))
            column.pack_start(widget, False, False, 0)

        tile, self.rows[heater] = heater_tile(
            self, heater, name, tool, width // 7, self._edit, self._power)
        self.rows[heater]["small"].set_visible(True)
        add(tile, 4.4)
        materials = Gtk.Box(spacing=gap // 2, homogeneous=True)
        # Four fit in a row, the keypad shows all of them
        preset_buttons = []
        for material, temp in presets(self._config, heater)[:4]:
            button = preset_button(self._gtk, None, material, temp)
            button.connect("clicked", self._preset, heater, material, temp)
            preset_buttons.append((material, temp, button))
            materials.pack_start(button, True, True, 0)
        add(materials, 3.2)

        label = Gtk.Label(label=_("Distance (mm)"), margin_top=gap)
        column.pack_start(label, False, False, 0)
        row = Gtk.Box(homogeneous=True)
        distances = {}
        for distance in DISTANCES:
            button = self._gtk.Button(
                label=_("Hold") if distance == HOLD else str(distance))
            button.get_style_context().add_class("horizontal_togglebuttons")
            button.connect("clicked", self._set_distance, heater, distance)
            row.pack_start(button, True, True, 0)
            distances[distance] = button
        add(row, 2.6)

        row = Gtk.Box(spacing=gap // 2, homogeneous=True)
        less = self._gtk.Button("decrease", None, None, self.bts * .7)
        more = self._gtk.Button("increase", None, None, self.bts * .7)
        less.connect("clicked", self._set_speed, heater, -1)
        more.connect("clicked", self._set_speed, heater, 1)
        speed = Gtk.Label(justify=Gtk.Justification.CENTER)
        for widget in (less, speed, more):
            row.pack_start(widget, True, True, 0)
        add(row, 2.9)

        row = Gtk.Box(spacing=gap // 2, homogeneous=True, vexpand=True)
        unload = self._gtk.Button("arrow-up", _("Unload"), None)
        load = self._gtk.Button("arrow-down", _("Load"), None)
        for button, direction in ((unload, -1), (load, 1)):
            button.connect("pressed", self._pressed, heater, direction)
            button.connect("clicked", self._clicked, heater, direction)
            row.pack_start(button, True, True, 0)
        column.pack_start(row, True, True, 0)
        self.columns[heater] = {
            "tool": tool, "distances": distances, "speed_label": speed,
            "move": (unload, load), "distance": None, "speed": 5,
            "presets": preset_buttons, "material": None}
        self._set_distance(None, heater, 10)
        self._set_speed(None, heater, 0)
        return column

    def activate(self):
        # The home page may have set other targets
        self.targets = kept_targets()
        self._refresh()

    def deactivate(self):
        self._stop()
        self._keypad_close()

    def process_update(self, action, data):
        if action == "notify_status_update":
            self._refresh()

    def _refresh(self):
        if self._printer is None:
            return
        for heater, column in self.columns.items():
            widgets = self.rows[heater]
            show_heater(self._printer, heater, widgets, self.targets[heater])
            self._show_material(heater)
            sensor = self._printer.get_stat(
                "%sfilament_sensor_t%d" % (FILAMENT_SENSOR, column["tool"]))
            if not sensor or not sensor.get("enabled"):
                color, text = style.BODY_PRIMARY, _("Sensor off")
            elif sensor.get("filament_detected"):
                color, text = style.SUCCESS, _("Filament")
            else:
                color, text = style.ERROR, _("No filament")
            widgets["small"].set_markup(
                "<small><span foreground='%s'>●</span> %s</small>"
                % (color, GLib.markup_escape_text(text)))
            set_ready(column["move"], self._idle()
                      and nozzle_ready(self._printer, heater))

    def _idle(self):
        return self._printer.state in ("ready", "paused")

    def _blocked(self):
        # A tap here must not change the heaters or the filament of a
        # running print (the Temperature page can)
        if self._idle():
            return False
        self._screen.show_popup_message(_("Pause the print first"), level=1)
        return True

    # Heating
    def _edit(self, widget, heater):
        if not self._blocked():
            super()._edit(widget, heater)

    def _power(self, widget, heater):
        if not self._blocked():
            super()._power(widget, heater)

    def _preset(self, widget, heater, material, temp):
        if self._blocked():
            return
        self.columns[heater]["material"] = material
        temp = int(min(temp, max_target(self._printer, heater)))
        self._keep(heater, temp)
        set_target(self._screen, heater, temp)
        self._refresh()

    def _show_material(self, heater):
        # The preset of the target in the tile; none for another target.
        # Materials may share a temperature (PLA, FLEX): the tapped one
        column = self.columns[heater]
        target = (self._printer.get_stat(heater, "target")
                  or self.targets[heater])
        names = [m for m, temp, _b in column["presets"] if temp == target]
        chosen = (column["material"] if column["material"] in names
                  else names[0] if names else None)
        for material, _temp, button in column["presets"]:
            context = button.get_style_context()
            if material == chosen:
                context.add_class("horizontal_togglebuttons_active")
            else:
                context.remove_class("horizontal_togglebuttons_active")

    # Distance and speed
    def _set_distance(self, widget, heater, distance):
        column = self.columns[heater]
        column["distance"] = distance
        for key, button in column["distances"].items():
            context = button.get_style_context()
            if key == distance:
                context.add_class("horizontal_togglebuttons_active")
            else:
                context.remove_class("horizontal_togglebuttons_active")

    def _set_speed(self, widget, heater, change):
        column = self.columns[heater]
        column["speed"] = min(max(column["speed"] + change, SPEEDS[0]),
                              SPEEDS[1])
        column["speed_label"].set_markup(
            "<b>%d %s</b>\n<small>%s</small>"
            % (column["speed"], _("mm/s"), _("Speed")))

    # Moving the filament.  The nozzle goes beside its parking wiper first,
    # which would press the filament into its silicone
    def _ready(self, heater):
        if self._blocked():
            return False
        if not nozzle_ready(self._printer, heater):
            self._screen.show_popup_message(
                _("Switch the nozzle on and wait until it is hot"), level=1)
            return False
        return True

    @staticmethod
    def _move(column, length):
        return "_SNAPMAKER_EXTRUDE TOOL=%d LENGTH=%.3f SPEED=%d" % (
            column["tool"], length, column["speed"] * 60)

    def _clicked(self, button, heater, direction):
        column = self.columns[heater]
        # A held button has its say in _pressed
        if column["distance"] == HOLD or not self._ready(heater):
            return
        # The button stays busy until the move is done (M400), so taps do
        # not pile up
        self._screen._send_action(button, "printer.gcode.script", {
            "script": "_SNAPMAKER_FILAMENT_POSITION TOOL=%d\n%s\nM400" % (
                column["tool"],
                self._move(column, direction * column["distance"]))})

    def _pressed(self, button, heater, direction):
        column = self.columns[heater]
        if column["distance"] != HOLD or not self._ready(heater):
            return
        self._stop()
        held = self.held = object()

        def answered(response, *args):
            if "error" in response:
                self._stop(held)
            elif self.held is held and self.feed is not None:
                self.feed.answered()

        def send(length):
            self._screen._ws.api.gcode_script(
                self._move(column, direction * length), answered)

        def in_place(response, *args):
            # Only now: pieces sent while the printer homes would all run
            # after the release
            if self.held is held and "error" not in response:
                self.feed = Feed(column["speed"], send)

        def poll():
            if self.held is not held:
                return False
            if (not button.get_state_flags() & Gtk.StateFlags.ACTIVE
                    or not self._idle()
                    or not nozzle_ready(self._printer, heater)
                    or (self.feed is not None and not self.feed.tick(
                        GLib.get_monotonic_time() / 1e6))):
                self._stop(held)
                return False
            return True

        self._screen._ws.api.gcode_script(
            "_SNAPMAKER_FILAMENT_POSITION TOOL=%d\nM400" % (column["tool"],),
            in_place)
        GLib.timeout_add(POLL_MS, poll)

    def _stop(self, held=None):
        if held is None or self.held is held:
            self.held = self.feed = None
