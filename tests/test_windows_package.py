import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIN = ROOT / "windows"

class WindowsPackageTest(unittest.TestCase):
    def read(self, name):
        return (WIN / name).read_text(encoding="utf-8")

    def test_files_exist(self):
        for name in ["install-windows.ps1", "تثبيت-نعناع-ويندوز.bat",
                     "backup-naanaa.ps1", "README-نقل-الخادم-إلى-ويندوز.md"]:
            self.assertTrue((WIN / name).is_file(), name)

    def test_installer_core(self):
        ps1 = self.read("install-windows.ps1")
        for needle in ["Tailscale.Tailscale", "tailscale ip -4",
                       "Register-ScheduledTask", "New-ScheduledTaskTrigger -AtLogOn",
                       "RestartCount 999", "100.64.0.0/10",
                       "supervisor.py", "/api/health", "naanaa-backup.zip",
                       "standby-timeout-ac 0"]:
            self.assertIn(needle, ps1)
        # لا أسرار مضمنة ولا فتح للإنترنت
        self.assertNotIn("0.0.0.0/0", ps1)
        self.assertEqual(ps1.count("{"), ps1.count("}"))
        self.assertEqual(ps1.count("("), ps1.count(")"))

    def test_bat_calls_installer(self):
        self.assertIn("install-windows.ps1", self.read("تثبيت-نعناع-ويندوز.bat"))

    def test_backup_warns_private(self):
        ps1 = self.read("backup-naanaa.ps1")
        self.assertIn("Compress-Archive", ps1)
        self.assertIn("لا ترفعها إلى GitHub", ps1)

    def test_readme_steps(self):
        md = self.read("README-نقل-الخادم-إلى-ويندوز.md")
        for needle in ["تغيير عنوان الخادم", "نفس حساب", "إيقاف Termux",
                       "لا ترفعها إلى GitHub"]:
            self.assertIn(needle, md)

if __name__ == "__main__":
    unittest.main()
