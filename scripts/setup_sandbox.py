import os
import shutil

ROOT = r"C:\Users\1111\3in1_docs"
SANDBOX = os.path.join(ROOT, "sandbox")
DATA_DIR = os.path.join(SANDBOX, "3in1-8_данные")
SHARED_DIR = os.path.join(DATA_DIR, "Общие_данные")
LO_PROFILE_USER = os.path.join(SANDBOX, "_lo_profile", "user")


def clean_sandbox():
    for sub in ["3in1-8_данные", "_lo_profile", "_verify"]:
        p = os.path.join(SANDBOX, sub)
        if os.path.exists(p):
            shutil.rmtree(p)
    for fn in ["Registrator.odt", "Sostavitel_Absent.odt", "Sostavitel_Secretariat.odt", "Sostavitel_Povestka.odt"]:
        p = os.path.join(SANDBOX, fn)
        if os.path.exists(p):
            os.remove(p)
    # Remove any LibreOffice lock files in sandbox
    if os.path.exists(SANDBOX):
        for name in os.listdir(SANDBOX):
            if name.startswith(".~lock."):
                os.remove(os.path.join(SANDBOX, name))


def setup_files():
    os.makedirs(SANDBOX, exist_ok=True)
    os.makedirs(os.path.join(DATA_DIR, "absent", "Служебные_данные"), exist_ok=True)
    os.makedirs(os.path.join(DATA_DIR, "present", "Служебные_данные"), exist_ok=True)
    os.makedirs(os.path.join(DATA_DIR, "povestka", "Служебные_данные"), exist_ok=True)
    os.makedirs(SHARED_DIR, exist_ok=True)
    os.makedirs(LO_PROFILE_USER, exist_ok=True)

    # Copy launchers and fixed modules
    shutil.copy2(os.path.join(ROOT, "Original", "Registrator.odt"), os.path.join(SANDBOX, "Registrator.odt"))
    shutil.copy2(os.path.join(ROOT, "Исправлено", "absent (1).odt"), os.path.join(DATA_DIR, "absent", "absent.odt"))
    shutil.copy2(os.path.join(ROOT, "Исправлено", "present (1).odt"), os.path.join(DATA_DIR, "present", "present.odt"))
    shutil.copy2(os.path.join(ROOT, "Исправлено", "povestka (1).odt"), os.path.join(DATA_DIR, "povestka", "povestka.odt"))

    # Anonymized structure.tsv (VERSION 2)
    structure_lines = [
        "VERSION\t2",
        "Z\tz1\tСлужба главного инженера\t1",
        "Z\tz2\tСлужба экономики и финансов\t2",
        "Z\tz3\tСлужба управления персоналом\t3",
        "Z\tz4\tСлужба капитального строительства\t4",
        "P\tp1\tz1\tглавный инженер\tСоколов Дмитрий Александрович\t1",
        "P\tp2\tz1\tначальник цеха\tИванов Иван Иванович\t2",
        "P\tp3\tz1\tначальник отдела эксплуатации\tСидоров Сидор Сидорович\t3",
        "P\tp4\tz1\tначальник лаборатории\tКозлов Андрей Сергеевич\t4",
        "P\tp5\tz1\tначальник участка ремонта\tМорозова Елена Викторовна\t5",
        "P\tp6\tz2\tзаместитель директора по экономике и финансам\tВолкова Ольга Николаевна\t1",
        "P\tp7\tz2\tначальник планово-экономического отдела\tОрлов Сергей Владимирович\t2",
        "P\tp8\tz3\tзаместитель директора по управлению персоналом\tЛебедева Марина Игоревна\t1",
        "P\tp9\tz4\tзаместитель директора по капитальному строительству\tНиколаев Павел Викторович\t1",
    ]
    with open(os.path.join(SHARED_DIR, "structure.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(structure_lines) + "\n")

    # Anonymized mail_recipients.tsv (9 tab-separated fields)
    mail_lines = [
        "Служба главного инженера\tИванов Иван Иванович\tначальник цеха\tuser1@example.local\tПетров Пётр Петрович\tзаместитель начальника цеха\treserve1@example.local\tОсновной\t1",
        "Служба экономики и финансов\tВолкова Ольга Николаевна\tзаместитель директора по экономике и финансам\tuser2@example.local\t\t\t\tОсновной\t1",
    ]
    with open(os.path.join(SHARED_DIR, "mail_recipients.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(mail_lines) + "\n")

    # Isolated LibreOffice profile: enable macros for sandbox & disable tips/first-run clutter
    xcu = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>0</value></prop></item>
  <item oor:path="/org.openoffice.Office.Common/Misc"><prop oor:name="ShowTipOfTheDay" oor:op="fuse"><value>false</value></prop></item>
  <item oor:path="/org.openoffice.Setup/Office"><prop oor:name="ooSetupInstCompleted" oor:op="fuse"><value>true</value></prop></item>
</oor:items>
"""
    with open(os.path.join(LO_PROFILE_USER, "registrymodifications.xcu"), "w", encoding="utf-8", newline="\n") as f:
        f.write(xcu)


if __name__ == "__main__":
    clean_sandbox()
    setup_files()
    print("Sandbox initialized cleanly at:", SANDBOX)
