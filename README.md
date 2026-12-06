## Which application should be used?

This repository contains the original OOP version and the integrated version.

For the combined OOP and Database Systems project, use:

```powershell
cd CropYield
uv run python app.py

# CropYield_OOP_project
CropYield: Crop Yield Monitoring System
Course: PROG211 -- Object-Oriented Programming 1
Institution: Limkokwing University of Creative Technology, Sierra
Leone
Project domain: Agriculture
Application: Single-file Python desktop application using PyQt6 and
PostgreSQL
1. Project overview
CropYield records and reviews crop production information for farms and
growing seasons. It stores farmer, farm, crop, harvested area,
production, expected yield and field observations.

Actual yield is calculated as:

Actual yield (t/ha) = (harvested production (kg) / 1000) / harvested area (ha)

The application records rainfall, soil type, fertilizer/manure,
irrigation, and pest/disease observations as context. It does not claim
that these observations caused a yield change and does not generate AI
forecasts.
2. Main features
- Add, view, search, update and delete crop records (CRUD).
- Store farmer, farm, district, crop, variety and season information.
- Record planting and harvest dates.
- Record harvested area in hectares and harvested production in
  kilograms.
- Calculate actual yield in tonnes per hectare and compare it with an
  optional user-entered target.
- Record rainfall, soil, fertilizer/manure, water management,
  production system and pest/disease observations.
- Dashboard with record count, harvested-record count, total
  production and average actual yield.
- Export the currently displayed records to CSV.
- Store records persistently in PostgreSQL.
3. Technology
- Python: application logic and object-oriented design.
- PyQt6: graphical user interface.
- PostgreSQL: relational database.
- psycopg2-binary: Python-to-PostgreSQL adapter.
- CSV: export format.
4. Project files
Keep the Python script and this README in the same directory:
crop_yield/
├── CropYield.py
├── README.md
└── .venv/                 # Local virtual environment; do not upload its contents
The application source is one Python file. The .venv directory
contains installed dependencies, not additional application source
files.
5. Requirements
1. Windows 10/11 (or another OS supported by Python and PyQt6).
2. Python 3.14 available through uv.
3. PostgreSQL installed and running.
4. VS Code recommended.
6. Setup on Windows using PowerShell and uv
Step 1: Open the project directory
In VS Code, open the folder containing CropYield.py, then open
Terminal → New Terminal.

Check the current directory:
Get-Location
Check that the script is in that directory:
Test-Path .\CropYield.py
The result should be True. If it is False, move/copy CropYield.py
into the opened folder or open the correct folder in VS Code.
Step 2: Create the virtual environment
Run from the project directory:
uv venv --clear --python 3.14 .venv
Check that its Python executable exists:
Test-Path .\.venv\Scripts\python.exe
The result should be True. If it is False, resolve the
virtual-environment creation error before continuing.
Step 3: Install dependencies
uv pip install --python .\.venv\Scripts\python.exe PyQt6 psycopg2-binary
Verify the imports:
.\.venv\Scripts\python.exe -c "import PyQt6, psycopg2; print('Dependencies installed successfully')"
Step 4: Create the PostgreSQL database
Open pgAdmin, connect to your PostgreSQL server, open Query Tool and
run:
CREATE DATABASE crop_yield_db;
Run this once only. If the database already exists, do not create it
again. The application creates its crop_records table automatically
after connecting.
Step 5: Configure the database login
The application defaults to host localhost, port 5432, database
crop_yield_db, username postgres, and an empty password.

Set the environment variables in the same PowerShell terminal before
launching the application. Replace the example password:
$env:PGHOST = "localhost"
$env:PGPORT = "5432"
$env:PGDATABASE = "crop_yield_db"
$env:PGUSER = "postgres"
$env:PGPASSWORD = "YOUR_POSTGRES_PASSWORD"
These variables apply to the current terminal session. Set them again in
a new terminal session unless you configure them permanently in Windows.
Step 6: Run the application
.\.venv\Scripts\python.exe .\CropYield.py
Use the same virtual-environment interpreter for installation and
running. This avoids installing packages into one Python interpreter and
launching the application with another.
7. Database design
The application creates one table named crop_records.
  Column                              Purpose
  id                                Primary key; unique record
identifier

  farmer_name                       Farmer's name

  farm_name                         Farm or plot name

  district                          District

  crop_name                         Crop

  variety                           Crop variety

  season                            Growing season

  planting_date                     Planting date

  harvest_date                      Harvest date; can be empty until
harvest

  harvested_area_ha                 Area harvested, in hectares

  harvested_kg                      Harvested production, in kilograms

  expected_yield_t_ha               Optional expected yield, in tonnes
per hectare

  rainfall_mm                       Optional recorded rainfall, in
millimetres

  soil_type                         Soil classification/description

  fertilizer                        Fertilizer or manure information

  irrigation                        Water-management method

  pest_disease                      Pest and disease observations

  production_system                 Conventional or organic

  notes                             Additional field notes
created_at                        Database record creation timestamp
Database constraints require positive harvested area, prevent negative
production/rainfall/expected-yield values, and prevent a harvest date
earlier than the planting date.
8. Object-oriented programming concepts
- Classes and objects: CropRecord, CropRepository,
  CropYieldMonitor and assessment classes.
- Encapsulation: validated properties protect measurements such as
  harvested area, production, expected yield and rainfall.
- Inheritance: IrrigatedCropRecord and RainfedCropRecord
  extend CropRecord; StandardAssessment and OrganicAssessment
  implement the assessment abstraction.
- Abstraction: YieldAssessment is an abstract base class with an
  abstract assess() method.
- Polymorphism: assessment classes implement different assess()
  behaviour; crop-record subclasses provide different farming
  summaries.
- Class method: CropRecord.from_database_row() constructs an
  object from a database row.
- Static methods: reusable validation and assessment helper
  methods.
- Data structures: lists hold displayed records and dictionaries
  map production systems to assessment objects.
- Database separation: CropRepository handles persistence
  separately from the GUI.
9. How to use the application
1. Launch CropYield and confirm the header reports a successful
   PostgreSQL connection.
2. Open Crop records.
3. Select Add crop record.
4. Enter farmer, farm, district, crop, variety, season, planting date
   and harvested area.
5. If the crop has not been harvested, leave the harvest date unset and
   harvested production at zero.
6. After harvest, enter the harvest date and total harvested production
   in kilograms.
7. Optionally enter expected yield, rainfall, soil, fertilizer/manure,
   water-management method and field observations.
8. Save the record. Actual yield is calculated when harvested
   production is present.
9. Select a row to review its assessment. Double-click a row or use
   Edit selected to update it.
10. Use Delete to remove a selected record after confirming the
    prompt.
11. Use the search box to filter records, or Export CSV to export
    the currently displayed list.
Example calculation
A plot has 2 hectares harvested and produces 6,000 kg of rice.
- Production in tonnes = 6,000 / 1,000 = 6 tonnes.
- Actual yield = 6 tonnes / 2 hectares = 3 tonnes per hectare.
Use the harvested area for the crop being recorded, not the entire farm
area unless the entire farm area was harvested for that crop.
10. Troubleshooting
ModuleNotFoundError: No module named 'psycopg2' or No module named 'PyQt6'
Install packages using the project interpreter:
uv pip install --python .\.venv\Scripts\python.exe PyQt6 psycopg2-binary
Then run with:
.\.venv\Scripts\python.exe .\CropYield.py
externally-managed-environment
Do not install packages into the externally managed base Python. Use the
project virtual environment commands in Section 6.
No such file or directory
Check the current folder and paths:
Get-Location
Get-ChildItem -Force
Test-Path .\CropYield.py
Test-Path .\.venv\Scripts\python.exe
Run the application from the directory containing CropYield.py.
PostgreSQL connection refused
- Confirm PostgreSQL is installed and its server/service is running.
- Confirm host and port are correct.
- Confirm crop_yield_db exists.
- Check username and password.
- Set PGHOST, PGPORT, PGDATABASE, PGUSER and PGPASSWORD in
  the terminal used to launch the application.
Database authentication failed
The supplied username or password does not match a valid PostgreSQL
login. Correct the environment variables and relaunch the application.
11. Agricultural interpretation and limitations
Actual yield is calculated from recorded harvested production and
harvested area. It describes the recorded plot and season.

Expected yield is a user-entered comparison target, not a prediction.
Rainfall, soil, fertilizer, irrigation and pest/disease fields are
contextual observations. Their presence does not establish a causal
relationship with yield.

For fair comparisons, crop, variety, season, units and the definition of
harvested area should be sufficiently comparable. Results depend on
accurate field measurements and complete data entry.
12. Suggested testing
1. Add a rice record with 2 ha harvested area and 6,000 kg production;
   confirm actual yield is 3.000 t/ha.
2. Add an unharvested record; confirm yield displays as pending.
3. Search for a farmer, farm, crop or district.
4. Edit a record and confirm changes remain after restarting the
   application.
5. Delete a test record and confirm it no longer appears.
6. Export records to CSV and open the exported file.
7. Test with incorrect database credentials and confirm the application
   reports a connection problem.
