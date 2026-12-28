# Tests of macros in config/snapmaker-j1-macros.cfg, rendered with Jinja2
# as Klipper does: python -m unittest discover tests
import os
import unittest

try:
    import jinja2
except ImportError:
    jinja2 = None

MACROS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                      "config", "snapmaker-j1-macros.cfg")


def macro_gcode(name):
    # The indented gcode: lines of the [gcode_macro <name>] section
    lines, inside, gcode = [], False, False
    with open(MACROS, encoding="utf-8") as f:
        for line in f:
            if line.startswith("["):
                if inside:
                    break
                inside = line.strip() == "[gcode_macro %s]" % (name,)
            elif inside and line.startswith("gcode:"):
                gcode = True
            elif inside and gcode and line.startswith((" ", "\n")):
                lines.append(line.strip())
    return "\n".join(lines)


def render(name, params, printer, **variables):
    # Klipper's delimiters: {% %} and { }
    env = jinja2.Environment("{%", "%}", "{", "}")
    env.globals["action_respond_info"] = lambda msg: ""
    out = env.from_string(macro_gcode(name)).render(
        params=params, printer=printer, **variables)
    return [line for line in out.splitlines()
            if line.strip() and not line.lstrip().startswith("#")]


@unittest.skipUnless(jinja2, "Jinja2 not installed")
class CalTemp(unittest.TestCase):
    def cal_temp(self, delta, bed, **params):
        printer = {"gcode_macro SNAPMAKER_CAL_MATERIAL":
                   {"nozzle_delta": delta, "bed": bed}}
        return render("_SNAPMAKER_CAL_TEMP", params, printer)

    def test_pla_keeps_the_file_values(self):
        self.assertEqual(self.cal_temp(0, 0, CMD="M109", T="1", S="210"),
                         ["M109 T1 S210.0"])
        self.assertEqual(self.cal_temp(0, 0, CMD="M140", S="65"),
                         ["M140 S65.0"])

    def test_petg_raises_nozzles_and_sets_the_bed(self):
        self.assertEqual(self.cal_temp(30, 75, CMD="m104", S="210"),
                         ["M104 S240.0"])
        self.assertEqual(self.cal_temp(30, 75, CMD="M190", S="65"),
                         ["M190 S75"])

    def test_off_stays_off(self):
        self.assertEqual(self.cal_temp(40, 90, CMD="M104", T="0", S="0"),
                         ["M104 T0 S0.0"])
        self.assertEqual(self.cal_temp(40, 90, CMD="M140", S="0"),
                         ["M140 S0.0"])


@unittest.skipUnless(jinja2, "Jinja2 not installed")
class CalBegin(unittest.TestCase):
    def test_thickness_goes_to_the_session(self):
        printer = {"toolhead": {"homed_axes": "xyz"}}
        self.assertEqual(render("SNAPMAKER_CAL_BEGIN", {}, printer)[-1],
                         "SNAPMAKER_CAL_START")
        self.assertEqual(render("SNAPMAKER_CAL_BEGIN", {"THICKNESS": "0"},
                                printer)[-1],
                         "SNAPMAKER_CAL_START THICKNESS=0")


@unittest.skipUnless(jinja2, "Jinja2 not installed")
class M204(unittest.TestCase):
    def accels(self, *lines, max_accel=8000):
        state = {"max_accel": max_accel, "accel_p": 0, "accel_t": 0}
        out = []
        for params in lines:
            for line in render("M204", params,
                               {"gcode_macro _SNAPMAKER_STATE": state}):
                if line.startswith("M204.1 S"):
                    out.append(float(line[8:]))
                else:
                    name, value = line.split("VARIABLE=")[1].split(" VALUE=")
                    state[name] = float(value)
        return out

    def test_p_and_t_in_separate_lines(self):
        self.assertEqual(self.accels({"P": "500"}, {"T": "10000"},
                                     {"P": "6000"}), [500, 500, 6000])

    def test_s_sets_both_and_the_noise_mode_limits(self):
        self.assertEqual(self.accels({"S": "500"}, {"T": "10000"},
                                     {"P": "2000"}), [500, 500, 2000])
        self.assertEqual(self.accels({"P": "5000", "T": "9000"},
                                     max_accel=3000), [3000])


@unittest.skipUnless(jinja2, "Jinja2 not installed")
class PowerLossRestore(unittest.TestCase):
    def heights(self, z, offset):
        printer = {"toolhead": {"axis_maximum": {"z": 205.409}}}
        lines = render("_SNAPMAKER_POWER_LOSS_RESTORE",
                       {"X": "10", "Y": "20", "Z": str(z),
                        "OFFSET_Z": str(offset)}, printer,
                       soften_height=1., soften_dwell=10, soften_speed=.1)
        return [round(float(line.split()[1][1:]), 3) for line in lines
                if line.startswith("G1 Z")]

    def test_comes_from_above(self):
        self.assertEqual(self.heights(50, .1), [52, 51, 50])

    def test_stays_in_range_at_the_top(self):
        self.assertEqual(self.heights(205.409, 0), [205.408] * 3)
        # The offset is added to the moves
        self.assertEqual(self.heights(205.309, .1), [205.308] * 3)
        self.assertEqual(self.heights(204, 0), [205.408, 205, 204])


@unittest.skipUnless(jinja2, "Jinja2 not installed")
class CalMaterial(unittest.TestCase):
    def material(self, **params):
        return render("SNAPMAKER_CAL_MATERIAL", params, {})[:2]

    def test_material_values(self):
        self.assertEqual(self.material(MATERIAL="petg"), [
            "SET_GCODE_VARIABLE MACRO=SNAPMAKER_CAL_MATERIAL"
            " VARIABLE=nozzle_delta VALUE=30",
            "SET_GCODE_VARIABLE MACRO=SNAPMAKER_CAL_MATERIAL"
            " VARIABLE=bed VALUE=75"])

    def test_temperatures_set_by_hand(self):
        # The delta is taken to PLA's 210C, as the files are sliced
        self.assertEqual(self.material(MATERIAL="PLA", NOZZLE="225",
                                       BED="70"), [
            "SET_GCODE_VARIABLE MACRO=SNAPMAKER_CAL_MATERIAL"
            " VARIABLE=nozzle_delta VALUE=15",
            "SET_GCODE_VARIABLE MACRO=SNAPMAKER_CAL_MATERIAL"
            " VARIABLE=bed VALUE=70"])


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(jinja2, "Jinja2 not installed")
class SensorNotice(unittest.TestCase):
    def notice(self, t0, t1):
        sensor = "snapmaker_j1_filament_sensor filament_sensor_t%d"
        return render("_SNAPMAKER_SENSOR_NOTICE", {},
                      {sensor % 0: {"enabled": t0}, sensor % 1: {"enabled": t1}})

    def test_both_on_is_silent(self):
        self.assertEqual(self.notice(True, True), [])

    def test_sensors_off_are_named(self):
        self.assertEqual(self.notice(True, False), [
            "M118 Filament sensor off on the right toolhead"
            " - a runout will not pause the print"])
        self.assertEqual(self.notice(False, False), [
            "M118 Filament sensor off on the left and right toolhead"
            " - a runout will not pause the print"])
