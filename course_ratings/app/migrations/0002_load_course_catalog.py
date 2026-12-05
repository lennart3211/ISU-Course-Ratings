"""Loads ISU's course catalog (course_data.csv in the repo root) into the Course table."""
import csv
from collections import Counter, defaultdict
from pathlib import Path

from django.db import migrations

CSV_PATH = Path(__file__).resolve().parents[3] / "course_data.csv"


def number(value, default=0):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def loadCatalog(apps, schema_editor):
    Department = apps.get_model("app", "Department")
    Course = apps.get_model("app", "Course")
    if Course.objects.exists() or not CSV_PATH.exists():
        return
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    # A department's code is the subject code most of its courses use (e.g. IT).
    subjects = defaultdict(Counter)
    for row in rows:
        subjects[row["Department(s)"].strip()][row["Subject code"].strip()] += 1
    departments = {
        name: Department.objects.create(name=name, departmentCode=codes.most_common(1)[0][0])
        for name, codes in subjects.items()
    }

    Course.objects.bulk_create([
        Course(
            title=row["Course Title"].strip(),
            catalogNumber=f'{row["Subject code"].strip()} {row["Catalog Number"].strip()}',
            level="GRADUATE" if row["Course Level (Undergraduate or Graduate)"] == "Graduate"
                  else "UNDERGRADUATE",
            description=row["Description"].strip(),
            credits=number(row["Credits/Units - Credits/Units - Max Credits/Units"], 3),
            department=departments[row["Department(s)"].strip()],
        )
        for row in rows
    ], batch_size=500)


def removeCatalog(apps, schema_editor):
    apps.get_model("app", "Course").objects.all().delete()
    apps.get_model("app", "Department").objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("app", "0001_initial")]
    operations = [migrations.RunPython(loadCatalog, removeCatalog)]
