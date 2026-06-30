import os
import io
import base64
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file
from dotenv import load_dotenv
import pandas as pd

# Load environment variables
load_dotenv()

# Import database utilities
import database

app = Flask(__name__)

# Flask configs
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "fallback-secret-key-1293848123")
UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Ensure upload directory exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# 14 Official School Election Positions
POSITIONS = [
    "SPL",
    "ASPL",
    "Sports Secretary",
    "Assistant Sports Secretary",
    "Cultural Secretary",
    "Assistant Cultural Secretary",
    "House Captain – Coral",
    "House Vice Captain – Coral",
    "House Captain – Jade",
    "House Vice Captain – Jade",
    "House Captain – Topaz",
    "House Vice Captain – Topaz",
    "House Captain – Sapphire",
    "House Vice Captain – Sapphire"
]

# Database initialization on startup
with app.app_context():
    try:
        database.init_db()
    except Exception as e:
        print(f"Database initialization warning: {e}")

# ----------------------------------------------------
# Authorization Decorator
# ----------------------------------------------------
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_logged_in'):
            flash("Please log in to access this page.", "error")
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

# ----------------------------------------------------
# Core Voting Routes
# ----------------------------------------------------
@app.route('/')
def index():
    return redirect(url_for('vote_page'))

@app.route('/vote', methods=['GET'])
def vote_page():
    try:
        # Fetch all candidates
        candidates = database.execute_read("SELECT * FROM candidates ORDER BY name ASC")
        
        # Group candidates by position
        candidates_by_position = {pos: [] for pos in POSITIONS}
        for cand in candidates:
            pos = cand['position']
            if pos in candidates_by_position:
                candidates_by_position[pos].append(cand)
                
    except Exception as e:
        print(f"Error fetching voting ballot candidates: {e}")
        candidates_by_position = {}
        flash("Could not connect to the database. Please check connection configurations.", "error")

    return render_template('vote.html', positions=POSITIONS, candidates_by_position=candidates_by_position)

@app.route('/vote/submit', methods=['POST'])
def submit_vote():
    # Gather selections from request form parameters
    selected_candidate_ids = []
    
    # Validate each of the 14 positions is checked
    validation_passed = True
    for i, position in enumerate(POSITIONS):
        field_name = f'position_{i}'
        cand_id = request.form.get(field_name)
        if not cand_id:
            validation_passed = False
            break
        selected_candidate_ids.append((cand_id, position))

    if not validation_passed:
        flash("Ballot validation failed. You must select one candidate for every position.", "error")
        return redirect(url_for('vote_page'))

    # Record the votes inside a single database transaction
    conn = database.get_db_connection()
    try:
        with conn.cursor() as cur:
            for cand_id, position in selected_candidate_ids:
                # Security sanity check: verify candidate ID exists and is running for correct position
                cur.execute("SELECT id FROM candidates WHERE id = %s AND position = %s", (cand_id, position))
                if not cur.fetchone():
                    raise ValueError(f"Invalid candidate election selection for position: {position}")

                # Insert the vote
                cur.execute(
                    "INSERT INTO votes (candidate_id, position) VALUES (%s, %s)",
                    (cand_id, position)
                )
        conn.commit()
    except Exception as e:
        conn.rollback()
        print(f"Transaction error when recording vote: {e}")
        flash("An error occurred while saving your ballot. Please try again.", "error")
        return redirect(url_for('vote_page'))
    finally:
        database.release_db_connection(conn)

    return redirect(url_for('success_page'))

@app.route('/success')
def success_page():
    return render_template('success.html')

# ----------------------------------------------------
# Admin Auth Routes
# ----------------------------------------------------
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if session.get('admin_logged_in'):
        return redirect(url_for('admin_dashboard'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        expected_username = os.environ.get("ADMIN_USERNAME", "admin")
        expected_password = os.environ.get("ADMIN_PASSWORD", "admin123")
        
        if username == expected_username and password == expected_password:
            session['admin_logged_in'] = True
            flash("Welcome back, Administrator!", "success")
            return redirect(url_for('admin_dashboard'))
        else:
            flash("Invalid credentials. Please try again.", "error")
            
    return render_template('admin/login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    flash("Successfully logged out from Administrator panel.", "success")
    return redirect(url_for('admin_login'))

# ----------------------------------------------------
# Admin Dashboard / Live Results
# ----------------------------------------------------
@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    try:
        # Fetch candidate vote stats
        # Left join guarantees candidates with 0 votes are listed
        query = """
            SELECT c.id, c.name, c.class, c.position, c.symbol_image, COUNT(v.id) AS votes
            FROM candidates c
            LEFT JOIN votes v ON c.id = v.candidate_id
            GROUP BY c.id
            ORDER BY c.position, votes DESC, c.name
        """
        results = database.execute_read(query)
        
        # Sort out candidates and compute winners by position
        candidate_votes = {pos: [] for pos in POSITIONS}
        winners = {}
        total_candidates = len(results)
        
        for cand in results:
            pos = cand['position']
            if pos in candidate_votes:
                candidate_votes[pos].append(cand)

        for pos in POSITIONS:
            pos_candidates = candidate_votes[pos]
            if pos_candidates:
                # The query returned candidates ordered by votes DESC
                top_cand = pos_candidates[0]
                winners[pos] = top_cand
            else:
                winners[pos] = None

        # Calculate Total Votes Cast (representing the total number of ballot sheets processed)
        # Using the first position (SPL) since every ballot requires this selection
        total_votes_res = database.execute_read(
            "SELECT COUNT(*) as count FROM votes WHERE position = %s",
            (POSITIONS[0],),
            fetch_one=True
        )
        total_votes = total_votes_res['count'] if total_votes_res else 0

    except Exception as e:
        print(f"Error compiling dashboard metrics: {e}")
        candidate_votes = {pos: [] for pos in POSITIONS}
        winners = {}
        total_votes = 0
        total_candidates = 0
        flash("Could not compile dashboard. Please verify database tables.", "error")

    return render_template(
        'admin/dashboard.html',
        positions=POSITIONS,
        candidate_votes=candidate_votes,
        winners=winners,
        total_votes=total_votes,
        total_candidates=total_candidates
    )

# ----------------------------------------------------
# Admin Candidate Management
# ----------------------------------------------------
@app.route('/admin/candidates')
@admin_required
def admin_candidates():
    try:
        candidates = database.execute_read("SELECT * FROM candidates ORDER BY position, name")
    except Exception as e:
        print(f"Error fetching candidates directory: {e}")
        candidates = []
        flash("Failed to retrieve candidate profiles.", "error")
        
    return render_template('admin/candidates.html', candidates=candidates)

def get_default_logo_base64():
    """Loads static/logo.png and returns a base64 encoded data URI."""
    try:
        logo_path = os.path.join(app.root_path, 'static', 'logo.png')
        if os.path.exists(logo_path):
            with open(logo_path, 'rb') as lf:
                logo_data = lf.read()
            encoded_logo = base64.b64encode(logo_data).decode('utf-8')
            return f"data:image/png;base64,{encoded_logo}"
    except Exception as e:
        print(f"Error loading logo fallback: {e}")
    # Fallback to standard SVG candidate outline if file is missing
    return "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='%236366f1'><path d='M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 3c1.66 0 3 1.34 3 3s-1.34 3-3 3-3-1.34-3-3 1.34-3 3-3zm0 14.2c-2.5 0-4.71-1.28-6-3.22.03-1.99 4-3.08 6-3.08 1.99 0 5.97 1.09 6 3.08-1.29 1.94-3.5 3.22-6 3.22z'/></svg>"

def process_symbol_image(image_source, current_symbol=None):
    """Processes either an uploaded file or URL string, returning Base64/url data to store."""
    if image_source == 'upload':
        file = request.files.get('symbol_file')
        if file and file.filename != '':
            # Encode as Base64 so it persists on Render's ephemeral storage
            file_data = file.read()
            encoded_string = base64.b64encode(file_data).decode('utf-8')
            mime_type = file.mimetype or 'image/png'
            return f"data:{mime_type};base64,{encoded_string}"
    elif image_source == 'url':
        url = request.form.get('symbol_url')
        if url and url.strip() != '':
            return url.strip()
            
    # Fallback to current registered symbol if updating
    return current_symbol

@app.route('/admin/candidates/add', methods=['GET', 'POST'])
@admin_required
def admin_add_candidate():
    if request.method == 'POST':
        name = request.form.get('name')
        cand_class = request.form.get('class')
        position = request.form.get('position')
        image_source = request.form.get('imageSource')
        
        # Validate position is in our approved list
        if position not in POSITIONS:
            flash("Invalid position selected.", "error")
            return redirect(url_for('admin_add_candidate'))

        # Process image setup
        symbol_image = process_symbol_image(image_source)
        
        if not symbol_image:
            symbol_image = get_default_logo_base64()

        try:
            database.execute_query(
                "INSERT INTO candidates (name, class, position, symbol_image) VALUES (%s, %s, %s, %s)",
                (name, cand_class, position, symbol_image)
            )
            flash(f"Successfully registered candidate {name} for {position}.", "success")
            return redirect(url_for('admin_candidates'))
        except Exception as e:
            print(f"Error registering candidate: {e}")
            flash("Failed to save candidate profile. Check logs.", "error")

    return render_template('admin/candidate_form.html', positions=POSITIONS, candidate=None)

@app.route('/admin/candidates/edit/<int:candidate_id>', methods=['GET', 'POST'])
@admin_required
def admin_edit_candidate(candidate_id):
    # Retrieve current candidate profile
    candidate = database.execute_read("SELECT * FROM candidates WHERE id = %s", (candidate_id,), fetch_one=True)
    if not candidate:
        flash("Candidate not found.", "error")
        return redirect(url_for('admin_candidates'))

    if request.method == 'POST':
        name = request.form.get('name')
        cand_class = request.form.get('class')
        position = request.form.get('position')
        image_source = request.form.get('imageSource')

        if position not in POSITIONS:
            flash("Invalid position selected.", "error")
            return redirect(url_for('admin_edit_candidate', candidate_id=candidate_id))

        # Process new image or fall back to current
        symbol_image = process_symbol_image(image_source, current_symbol=candidate['symbol_image'])
        
        if not symbol_image:
            flash("A candidate symbol image is required.", "error")
            return redirect(url_for('admin_edit_candidate', candidate_id=candidate_id))

        try:
            database.execute_query(
                "UPDATE candidates SET name = %s, class = %s, position = %s, symbol_image = %s WHERE id = %s",
                (name, cand_class, position, symbol_image, candidate_id)
            )
            flash(f"Successfully updated candidate {name}.", "success")
            return redirect(url_for('admin_candidates'))
        except Exception as e:
            print(f"Error editing candidate: {e}")
            flash("Failed to update candidate profile.", "error")

    return render_template('admin/candidate_form.html', positions=POSITIONS, candidate=candidate)

@app.route('/admin/candidates/delete/<int:candidate_id>', methods=['POST'])
@admin_required
def admin_delete_candidate(candidate_id):
    try:
        database.execute_query("DELETE FROM candidates WHERE id = %s", (candidate_id,))
        flash("Candidate successfully deleted.", "success")
    except Exception as e:
        print(f"Error deleting candidate: {e}")
        flash("Failed to delete candidate profile.", "error")
    return redirect(url_for('admin_candidates'))

# ----------------------------------------------------
# Admin Excel Bulk Import Helper Functions
# ----------------------------------------------------
def normalize_position_string(pos_name):
    if not pos_name:
        return ""
    # Lowercase and strip spaces
    s = str(pos_name).lower().strip()
    
    # Split into words to safely expand abbreviations without corrupting whole words
    words = s.split()
    for idx, w in enumerate(words):
        w_clean = w.rstrip('.')
        if w_clean in ['sec', 'secy', 'secre']:
            words[idx] = 'secretary'
        elif w_clean == 'ass':
            words[idx] = 'assistant'
    s = " ".join(words)
    
    # Normalize en-dashes, em-dashes, and hyphens to standard hyphen '-'
    s = s.replace("–", "-").replace("—", "-").replace(" - ", "-").replace(" -", "-").replace("- ", "-")
    # Collapse double spaces
    s = " ".join(s.split())
    # Remove spaces around hyphens again (just in case)
    while " -" in s or "- " in s:
        s = s.replace(" -", "-").replace("- ", "-")
    return s

def get_canonical_position(excel_pos):
    norm_excel = normalize_position_string(excel_pos)
    for pos in POSITIONS:
        if normalize_position_string(pos) == norm_excel:
            return pos
    return None

def extract_excel_images(file_stream):
    """
    Extracts embedded cell images from the Excel sheet and returns a dictionary
    mapping (row_index_0_based_relative_to_pandas_data_rows) -> base64_image_string
    """
    images_dict = {}
    try:
        import openpyxl
        
        file_stream.seek(0)
        wb = openpyxl.load_workbook(file_stream)
        ws = wb.active
        
        # 1. Detect header row and symbol column index
        symbol_col_idx = None
        header_row_idx = None
        for r in range(1, 11):
            row_vals = [str(ws.cell(row=r, column=c).value).lower().strip() for c in range(1, ws.max_column + 1)]
            has_name = any('name' in val or 'student' in val for val in row_vals)
            has_class = any('class' in val or 'grade' in val for val in row_vals)
            has_pos = any('position' in val or 'post' in val for val in row_vals)
            if has_name and has_class and has_pos:
                header_row_idx = r
                for c in range(1, ws.max_column + 1):
                    val = str(ws.cell(row=r, column=c).value).lower().strip()
                    if 'symbol' in val:
                        symbol_col_idx = c - 1  # 0-indexed
                        break
                break
                
        if header_row_idx is None:
            header_row_idx = 1
        if symbol_col_idx is None:
            symbol_col_idx = 4  # column E (0-indexed 4)
            
        print(f"DEBUG openpyxl: header_row_idx={header_row_idx}, symbol_col_idx={symbol_col_idx}")
        
        # 2. Iterate worksheet images
        if hasattr(ws, '_images') and ws._images:
            for img in ws._images:
                try:
                    col = None
                    row = None
                    anchor = img.anchor
                    if anchor is not None:
                        if hasattr(anchor, '_from') and anchor._from is not None:
                            col = anchor._from.col
                            row = anchor._from.row
                        elif hasattr(anchor, 'col') and anchor.col is not None:
                            col = anchor.col
                            row = anchor.row
                    
                    if col is None or row is None:
                        continue
                        
                    if col == symbol_col_idx:
                        # Extract raw image data directly from BytesIO stream
                        img_data = img.ref.getvalue()
                        b64_data = base64.b64encode(img_data).decode('utf-8')
                        img_format = img.format if img.format else 'png'
                        mime = f"image/{img_format.lower()}"
                        if img_format.lower() == 'jpg' or img_format.lower() == 'jpeg':
                            mime = 'image/jpeg'
                            
                        # The row index in pandas starts at header_row_idx + 1 (1-based Excel row, e.g. row 4 corresponds to df index 0 when header is row 3)
                        df_row_idx = row - (header_row_idx + 1)
                        if df_row_idx >= 0:
                            images_dict[df_row_idx] = f"data:{mime};base64,{b64_data}"
                except Exception as img_err:
                    print(f"DEBUG openpyxl: Error processing single image: {img_err}")
                    continue
        print(f"DEBUG openpyxl: Extracted {len(images_dict)} images from sheet.")
    except Exception as e:
        print(f"DEBUG openpyxl: Failed to extract Excel images: {e}")
    return images_dict

# ----------------------------------------------------
# Admin Excel Bulk Import
# ----------------------------------------------------
@app.route('/admin/candidates/import', methods=['POST'])
@admin_required
def admin_bulk_import():
    file = request.files.get('file')
    if not file or file.filename == '':
        flash("Please select a file to import.", "error")
        return redirect(url_for('admin_dashboard'))
        
    if not file.filename.endswith('.xlsx'):
        flash("Invalid file format. Please upload an Excel workbook (.xlsx).", "error")
        return redirect(url_for('admin_dashboard'))

    try:
        # Extract drawings from cells before pandas consumes the stream
        images_dict = extract_excel_images(file)

        # Load raw data to scan for the header row (in case there are title rows or merged cells at the top)
        file.seek(0)
        df_raw = pd.read_excel(file, header=None)
        
        header_idx = 0
        found_header = False
        for i in range(min(10, len(df_raw))):
            row_vals = [str(val).lower().strip() for val in df_raw.iloc[i] if pd.notna(val)]
            has_name = any('name' in val or 'student' in val for val in row_vals)
            has_class = any('class' in val or 'grade' in val for val in row_vals)
            has_pos = any('position' in val or 'post' in val for val in row_vals)
            if has_name and has_class and has_pos:
                header_idx = i
                found_header = True
                break
                
        # Reload file using the detected header row
        file.seek(0)
        if found_header:
            df = pd.read_excel(file, header=header_idx)
        else:
            df = pd.read_excel(file)

        # Standardize columns to simplify processing
        df.columns = [str(c).lower().strip() for c in df.columns]
        print(f"DEBUG: Found Excel columns: {list(df.columns)}")
        
        # Dynamically map custom column headers
        name_col = None
        for col in ['name of the student', 'name', 'student name', 'student_name']:
            if col in df.columns:
                name_col = col
                break
                
        class_col = None
        for col in ['class', 'grade', 'class/grade']:
            if col in df.columns:
                class_col = col
                break
                
        position_col = None
        for col in ['position', 'post', 'electoral position']:
            if col in df.columns:
                position_col = col
                break
                
        symbol_col = None
        for col in ['symbol', 'symbol_image', 'symbol image', 'symbol_image_url']:
            if col in df.columns:
                symbol_col = col
                break

        # Forward fill merged cells in the position column
        if position_col:
            df[position_col] = df[position_col].ffill()

        if not name_col or not class_col or not position_col:
            flash(f"Import failed. Spreadsheet must contain columns representing Name (found: {name_col is not None}), Class (found: {class_col is not None}), and Position (found: {position_col is not None}). Detected columns: {', '.join(list(df.columns))}", "error")
            return redirect(url_for('admin_dashboard'))
            
        success_count = 0
        error_count = 0
        invalid_positions_list = []
        
        # Database transaction
        conn = database.get_db_connection()
        try:
            with conn.cursor() as cur:
                for idx, row in df.iterrows():
                    # Sanitize fields using mapped headers
                    name = str(row[name_col]).strip() if pd.notna(row[name_col]) else ""
                    cand_class = str(row[class_col]).strip() if pd.notna(row[class_col]) else ""
                    position = str(row[position_col]).strip() if pd.notna(row[position_col]) else ""
                    
                    # Silently skip completely empty rows (common at the bottom of Excel files)
                    if not name and not cand_class and not position:
                        continue

                    if not name or not cand_class or not position:
                        error_count += 1
                        continue

                    # Validate position matching
                    canonical_position = get_canonical_position(position)
                    if not canonical_position:
                        error_count += 1
                        if position not in invalid_positions_list:
                            invalid_positions_list.append(position)
                        continue

                    # Handle symbol image (check extracted cell images first)
                    symbol_image = ""
                    if idx in images_dict:
                        symbol_image = images_dict[idx]

                    if not symbol_image and symbol_col and pd.notna(row[symbol_col]):
                        symbol_image = str(row[symbol_col]).strip()
                        
                    if not symbol_image:
                        symbol_image = get_default_logo_base64()

                    cur.execute(
                        "INSERT INTO candidates (name, class, position, symbol_image) VALUES (%s, %s, %s, %s)",
                        (name, cand_class, canonical_position, symbol_image)
                    )
                    success_count += 1
            conn.commit()
            
            feedback_msg = f"Successfully imported {success_count} candidates."
            if error_count > 0:
                feedback_msg += f" Skipped {error_count} records due to formatting or invalid positions: {', '.join(invalid_positions_list[:3])}."
                flash(feedback_msg, "warning")
            else:
                flash(feedback_msg, "success")
                
        except Exception as trans_err:
            conn.rollback()
            raise trans_err
        finally:
            database.release_db_connection(conn)

    except Exception as e:
        print(f"Error parsing Excel workbook: {e}")
        flash(f"An error occurred while uploading candidates: {e}", "error")

    return redirect(url_for('admin_dashboard'))

# ----------------------------------------------------
# Admin Excel Results Export
# ----------------------------------------------------
@app.route('/admin/export')
@admin_required
def admin_export():
    try:
        # Fetch candidate vote stats
        query = """
            SELECT c.position, c.name, c.class, COUNT(v.id) AS votes
            FROM candidates c
            LEFT JOIN votes v ON c.id = v.candidate_id
            GROUP BY c.id
            ORDER BY c.position, votes DESC, c.name
        """
        results = database.execute_read(query)
        
        # 1. Compile Detailed list
        df_detailed = pd.DataFrame(results)
        if not df_detailed.empty:
            df_detailed.columns = ['Position', 'Candidate Name', 'Class', 'Votes Received']
        else:
            df_detailed = pd.DataFrame(columns=['Position', 'Candidate Name', 'Class', 'Votes Received'])

        # 2. Compile Winners list
        winners_list = []
        for pos in POSITIONS:
            # First element matches since it's pre-sorted votes DESC
            pos_results = [r for r in results if r['position'] == pos]
            if pos_results and pos_results[0]['votes'] > 0:
                winner = pos_results[0]
                winners_list.append({
                    "Position": pos,
                    "Winner Name": winner['name'],
                    "Class": winner['class'],
                    "Votes": winner['votes']
                })
            else:
                winners_list.append({
                    "Position": pos,
                    "Winner Name": "No Votes Cast / Candidates",
                    "Class": "N/A",
                    "Votes": 0
                })
        df_winners = pd.DataFrame(winners_list)

        # Output to BytesIO memory buffer
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df_winners.to_excel(writer, sheet_name='Election Winners', index=False)
            df_detailed.to_excel(writer, sheet_name='All Candidate Votes', index=False)
            
        output.seek(0)
        
        return send_file(
            output,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name="ABS_Vidhya_Mandhir_Election_Results_2026.xlsx"
        )

    except Exception as e:
        print(f"Error compiling Excel export: {e}")
        flash("Failed to generate Excel export file. Please check candidate entries.", "error")
        return redirect(url_for('admin_dashboard'))

# ----------------------------------------------------
# Admin Reset Election
# ----------------------------------------------------
@app.route('/admin/reset', methods=['POST'])
@admin_required
def admin_reset_election():
    try:
        # Wipe all records from votes table
        database.execute_query("DELETE FROM votes")
        flash("The election has been successfully reset. All cast votes have been wiped.", "success")
    except Exception as e:
        print(f"Error resetting votes database: {e}")
        flash("Failed to clear election data.", "error")
        
    return redirect(url_for('admin_dashboard'))

if __name__ == '__main__':
    # Standard local Flask configuration
    app.run(host='0.0.0.0', port=5000, debug=True)
