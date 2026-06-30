# School Election Portal (Flask + Supabase)

A secure, modern, mobile-responsive, and touchscreen-optimized Student Council Election Portal. It is built using **Flask (Python)**, **Bootstrap 5 (Vanilla CSS/JS)**, and **Supabase PostgreSQL**.

This system supports single-session voting across 14 council positions, detailed local and modal confirmation ballot review, an administrator panel with dynamic charts (Chart.js), results exports to Excel, a database reset mechanism, and bulk candidate uploads from `.xlsx` files.

---

## Database Setup (Supabase)

1. Sign in to your [Supabase Dashboard](https://supabase.com/).
2. Create a new project.
3. Go to the **SQL Editor** in the left navigation sidebar.
4. Click **New Query**, copy the contents of [schema.sql](file:///schema.sql), paste it into the editor, and click **Run**.
5. Go to **Project Settings** > **Database**.
6. Copy the **Connection String** (under URI format). Ensure you replace `[YOUR-PASSWORD]` with the database password you chose during setup.
   - Example connection string: `postgresql://postgres:MySecurePassword123@db.projectref.supabase.co:5432/postgres`

---

## Local Development Setup

### 1. Clone & Environment setup
Navigate to your project directory:

```bash
# Create a virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy the `.env.example` file to a new file named `.env`:

```bash
copy .env.example .env
```

Open `.env` and fill in the values:
- `DATABASE_URL`: Your Supabase connection string URI.
- `FLASK_SECRET_KEY`: A random secure string for encrypting cookie sessions.
- `ADMIN_USERNAME`: Login username for the dashboard (defaults to `admin`).
- `ADMIN_PASSWORD`: Login password for the dashboard (defaults to `admin123`).

### 3. Run the App Locally
```bash
python app.py
```
Open your browser and navigate to `http://localhost:5000` to view the voting page. Access the administrator dashboard at `http://localhost:5000/admin/login`.

---

## Excel Candidate Bulk Import Template

To register all election candidates in one click, prepare an Excel `.xlsx` file with the following columns:

| name | class | position | symbol_image |
| :--- | :--- | :--- | :--- |
| Candidate Name | Student Class | Valid Election Position | Optional URL or base64 data |

### Rules for Excel Upload
- **Mandatory columns**: `name`, `class`, and `position`. (Case-insensitive column header names).
- **Position column**: Must exactly match one of the 14 valid positions listed below:
  - `SPL`
  - `Sports Secretary`
  - `Cultural Secretary`
  - `House Captain – Coral`
  - `House Captain – Jade`
  - `House Captain – Topaz`
  - `House Captain – Sapphire`
  - `ASPL`
  - `Assistant Sports Secretary`
  - `Assistant Cultural Secretary`
  - `House Vice Captain – Coral`
  - `House Vice Captain – Jade`
  - `House Vice Captain – Topaz`
  - `House Vice Captain – Sapphire`
- **Symbols**: If the `symbol_image` column is empty or missing, a default professional SVG election badge icon will be automatically assigned. You can upload custom images later inside the admin panel.

---

## Deployment on Render

### Step 1: Push codebase to GitHub
Initialize git and push your codebase to a private or public GitHub repository.

### Step 2: Create Web Service on Render
1. Log in to [Render](https://render.com/).
2. Click **New +** and select **Web Service**.
3. Connect your GitHub repository containing the portal codebase.
4. Configure the service settings:
   - **Name**: `school-election-portal`
   - **Language/Runtime**: `Python`
   - **Branch**: `main` (or your default branch)
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app`

### Step 3: Configure Environment Variables
1. Go to the **Environment** tab of your Render Web Service.
2. Click **Add Environment Variable** and define:
   - `DATABASE_URL` = (Your Supabase PostgreSQL Connection string URI)
   - `FLASK_SECRET_KEY` = (A long, random, secure key string)
   - `ADMIN_USERNAME` = `admin`
   - `ADMIN_PASSWORD` = `admin123` (or your chosen secure credential)
3. Click **Save Changes**.

Render will trigger a build and host the application. The voting system is now fully live!
"# election-portal" 
