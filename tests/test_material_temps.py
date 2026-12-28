# The material temperatures are the same in the presets of the touch
# screen, in the calibration pages and in the calibration macro
import ast, configparser, os, re, unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


class MaterialTempsTest(unittest.TestCase):
    def test_same_everywhere(self):
        pages = ast.literal_eval(re.search(
            r"^MATERIAL_TEMPS = (\{.*\})",
            read("klipperscreen", "snapmaker_j1", "flows.py"), re.M).group(1))
        macro = ast.literal_eval(re.search(
            r"set materials = (\{.*?\}) %",
            read("config", "snapmaker-j1-macros.cfg")).group(1))
        presets = configparser.ConfigParser()
        presets.read_string(
            read("klipperscreen", "snapmaker_j1", "snapmaker_j1.conf"))
        self.assertEqual(set(pages), set(macro))
        for name, (nozzle, bed) in pages.items():
            preset = presets["preheat " + name]
            self.assertEqual(preset.getint("extruder"), nozzle)
            self.assertEqual(preset.getint("extruder1"), nozzle)
            self.assertEqual(preset.getint("bed"), bed)
            self.assertEqual(macro[name][0], nozzle)
            # 0: the bed as sliced
            self.assertIn(macro[name][1], (0, bed))


if __name__ == "__main__":
    unittest.main()
