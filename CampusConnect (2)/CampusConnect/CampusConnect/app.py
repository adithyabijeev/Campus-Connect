from flask import Flask, render_template, jsonify, request, session
import sqlite3, hashlib
from pathlib import Path

app = Flask(__name__)
app.secret_key = 'campusconnect_secret_2026'
DB_PATH = Path(__file__).resolve().parent / 'campusconnect.db'


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()


def init_db():
    conn = get_db()
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        branch TEXT,
        semester TEXT,
        skills TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS coordinators (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        department TEXT,
        employee_id TEXT,
        proof_type TEXT,
        proof_number TEXT,
        verified INTEGER DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS competitions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        category TEXT NOT NULL,
        location TEXT NOT NULL,
        date TEXT NOT NULL,
        time TEXT,
        fee INTEGER DEFAULT 0,
        status TEXT DEFAULT 'Open',
        branch TEXT,
        semester TEXT,
        teacher TEXT,
        coordinator TEXT,
        coordinator_email TEXT,
        eligibility TEXT,
        recommended_course TEXT,
        rules TEXT,
        description TEXT,
        created_by INTEGER
    );

    CREATE TABLE IF NOT EXISTS courses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        type TEXT,
        subject TEXT,
        mentor TEXT,
        duration TEXT,
        price INTEGER DEFAULT 0,
        level TEXT,
        description TEXT,
        department TEXT DEFAULT 'General',
        subtopics TEXT DEFAULT ''
    );

    CREATE TABLE IF NOT EXISTS feedbacks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT,
        message TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS contacts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT,
        subject TEXT,
        message TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS registrations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        item_id INTEGER NOT NULL,
        item_type TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    ''')

    cols = [r['name'] for r in conn.execute("PRAGMA table_info(competitions)").fetchall()]
    if 'rules' not in cols:
        conn.execute("ALTER TABLE competitions ADD COLUMN rules TEXT")

    course_cols = [r['name'] for r in conn.execute("PRAGMA table_info(courses)").fetchall()]
    if 'department' not in course_cols:
        conn.execute("ALTER TABLE courses ADD COLUMN department TEXT DEFAULT 'General'")
    if 'subtopics' not in course_cols:
        conn.execute("ALTER TABLE courses ADD COLUMN subtopics TEXT DEFAULT ''")

    # Migrate registrations table — older DBs may not have item_id / item_type
    reg_cols = [r['name'] for r in conn.execute("PRAGMA table_info(registrations)").fetchall()]
    if 'item_id' not in reg_cols:
        conn.execute("DROP TABLE IF EXISTS registrations")
        conn.execute('''
            CREATE TABLE registrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                item_id INTEGER NOT NULL,
                item_type TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )''')

    # Add college_id and phone to students table if missing
    student_cols = [r['name'] for r in conn.execute("PRAGMA table_info(students)").fetchall()]
    if 'college_id' not in student_cols:
        conn.execute("ALTER TABLE students ADD COLUMN college_id TEXT DEFAULT ''")
    if 'phone' not in student_cols:
        conn.execute("ALTER TABLE students ADD COLUMN phone TEXT DEFAULT ''")

    # Create notifications table if missing
    conn.execute('''
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )''')
    conn.commit()

    if conn.execute('SELECT COUNT(*) FROM competitions').fetchone()[0] == 0:
        conn.executescript('''
        INSERT INTO competitions (title,category,location,date,time,fee,status,branch,semester,teacher,coordinator,coordinator_email,eligibility,recommended_course,rules,description) VALUES
        ('CodeSprint Kerala','Hackathon','Kochi','2026-06-12','9:00 AM - 6:00 PM',0,'Open','CSE','S4-S8','Arjun Nair','Riya Joseph','riya@campus.edu','Basic coding knowledge and team participation','Hackathon Starter Path','Teams of 2 to 4 students. Original idea only. Bring laptop and college ID. Final submission before 5 PM.','State-level hackathon focused on social-impact ideas.'),
        ('Rhythm Clash','Dance','Thrissur','2026-06-21','2:00 PM - 7:00 PM',150,'Selection','Any','S1-S8','Lekha Miss','Anu Thomas','anu@campus.edu','Audition required','Stage Performance Clinic','Solo and group dance allowed. Costume should be decent. Music track must be submitted one day before event. Maximum performance 6 minutes.','Inter-college dance competition.'),
        ('Battle of Bands','Music','Kottayam','2026-07-05','5:00 PM - 9:00 PM',200,'Open','Any','S1-S8','Music Club Panel','Anu Thomas','anu@campus.edu','Campus screening required','Stage Performance Clinic','Only live performance allowed. Maximum 6 members per team. Vulgar lyrics not allowed. Sound check starts one hour early.','Music event for singers and bands.'),
        ('UI Design Jam','Design','Ernakulam','2026-06-28','10:00 AM - 4:00 PM',100,'Open','CSE','S2-S8','Figma Lab','Riya Joseph','riya@campus.edu','Interest in design','Design Sprint Basics','Individual participation only. Use Figma or Adobe XD. Submit mobile and desktop screens. Short presentation required.','Design challenge for posters and app UI.'),
        ('SpeakUp Challenge','Speaking','Kochi','2026-06-30','11:00 AM - 2:00 PM',50,'Open','Any','S1-S8','English Club','Meera Das','meera@campus.edu','English speaking confidence','Presentation and Pitching','Topic will be given on the spot. 3 minutes preparation time. 4 minutes speech limit. Judges decision is final.','Public speaking and presentation competition.'),
        ('Creative Writing Cup','Writing','Thrissur','2026-07-10','10:00 AM - 1:00 PM',50,'Open','Any','S1-S8','Literary Club','Nila Roy','nila@campus.edu','Interest in writing','Presentation and Pitching','Original writing only. No plagiarism. Theme announced at venue. Word limit must be followed strictly.','Writing contest for essay, short story and creative expression.'),
        ('Stage Acting Fest','Acting','Ernakulam','2026-07-15','3:00 PM - 8:00 PM',150,'Selection','Any','S1-S8','Drama Club','Varun Paul','varun@campus.edu','Short audition may be required','Stage Performance Clinic','Team size up to 8. Family-friendly content only. Props allowed. Time limit 10 minutes including setup.','Inter-college acting and stage performance competition.');

        INSERT INTO courses (title,type,subject,mentor,duration,price,level,description,department,subtopics) VALUES
        ('Hackathon Starter Path','Self Learning','Web Development','Arjun Nair','4 weeks',0,'Beginner','Frontend, Git, pitching and mini-project preparation for hackathons.','Computer Science','HTML Basics,CSS Layouts,JavaScript ES6,Git & GitHub,Project Pitching'),
        ('Stage Performance Clinic','Paid','Performing Arts','Lekha Miss','2 weeks',499,'Beginner','Stage confidence, choreography, expressions and performance practice.','Arts','Stage Presence,Choreography Basics,Facial Expressions,Costume & Props,Performance Practice'),
        ('Presentation and Pitching','Custom','Communication','Faculty Panel','1 week',99,'All levels','Pitch deck flow, speaking practice and faculty comments.','Communication','Slide Design,Voice Modulation,Body Language,Q&A Handling,Storytelling'),
        ('Design Sprint Basics','Custom','UI Design','Figma Lab','10 days',199,'Intermediate','Posters, app layouts and design submissions.','Computer Science','Figma Fundamentals,Color Theory,Typography,Mobile UI Patterns,Prototyping'),
        ('Data Structures & Algorithms','Paid','Computer Science','Dr. Rajesh Kumar','8 weeks',799,'Intermediate','Master DSA concepts essential for competitive programming and placements.','Computer Science','Arrays & Strings,Linked Lists,Trees & Graphs,Dynamic Programming,Sorting Algorithms'),
        ('Digital Marketing Essentials','Self Learning','Marketing','Priya Menon','3 weeks',0,'Beginner','SEO, social media strategy and content creation for modern digital landscape.','Business','SEO Fundamentals,Social Media Strategy,Content Writing,Email Marketing,Analytics'),
        ('Machine Learning Foundations','Paid','Data Science','Dr. Anitha Raj','6 weeks',999,'Advanced','Supervised, unsupervised learning and model evaluation techniques.','Computer Science','Python for ML,Linear Regression,Classification,Clustering,Model Evaluation'),
        ('Public Speaking Mastery','Custom','Communication','English Club Faculty','2 weeks',149,'All levels','Build confidence and articulation for speeches, debates and interviews.','Communication','Overcoming Stage Fright,Debate Techniques,Interview Skills,Extempore Speaking,Persuasion');
        ''')

    conn.commit()
    conn.close()


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/register')
def register_page():
    return render_template('register.html')


@app.route('/api/competitions')
def get_competitions():
    conn = get_db()
    rows = conn.execute('SELECT * FROM competitions ORDER BY date ASC').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/search')
def search_competitions():
    query = request.args.get('q', '').strip().lower()
    conn = get_db()
    comp_rows = conn.execute('SELECT * FROM competitions ORDER BY date ASC').fetchall()
    course_rows = conn.execute('SELECT * FROM courses').fetchall()
    conn.close()
    competitions = [dict(r) for r in comp_rows]
    courses = [dict(r) for r in course_rows]
    if not query:
        return jsonify({'competitions': competitions, 'courses': courses})

    def score_match(text, q):
        text = text.lower()
        if q in text:
            return 2 if text.startswith(q) else 1
        for word in text.split():
            if word.startswith(q):
                return 1
        return 0

    filtered_comps = []
    for item in competitions:
        hay = ' '.join([str(item.get(k,'')) for k in ['title','category','location','teacher','coordinator','description','eligibility','rules']]).lower()
        sc = score_match(hay, query)
        if sc > 0:
            filtered_comps.append((sc, item))
    filtered_comps.sort(key=lambda x: -x[0])

    filtered_courses = []
    for item in courses:
        hay = ' '.join([str(item.get(k,'')) for k in ['title','type','subject','mentor','description','department','subtopics']]).lower()
        sc = score_match(hay, query)
        if sc > 0:
            filtered_courses.append((sc, item))
    filtered_courses.sort(key=lambda x: -x[0])

    return jsonify({
        'competitions': [x[1] for x in filtered_comps],
        'courses': [x[1] for x in filtered_courses]
    })


@app.route('/api/courses')
def get_courses():
    conn = get_db()
    rows = conn.execute('SELECT * FROM courses').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/courses/departments')
def get_departments():
    conn = get_db()
    rows = conn.execute('SELECT DISTINCT department FROM courses').fetchall()
    conn.close()
    return jsonify([r['department'] for r in rows if r['department']])


@app.route('/api/courses/by_department')
def courses_by_department():
    dept = request.args.get('department', '')
    subj = request.args.get('subject', '')
    subtopic = request.args.get('subtopic', '')
    conn = get_db()
    if dept and subj and subtopic:
        rows = conn.execute("SELECT * FROM courses WHERE department=? AND subject=? AND subtopics LIKE ?",
                            (dept, subj, f'%{subtopic}%')).fetchall()
    elif dept and subj:
        rows = conn.execute("SELECT * FROM courses WHERE department=? AND subject=?", (dept, subj)).fetchall()
    elif dept:
        rows = conn.execute("SELECT * FROM courses WHERE department=?", (dept,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM courses").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/student/register', methods=['POST'])
def student_register():
    d = request.get_json()
    conn = get_db()
    try:
        conn.execute('INSERT INTO students (name,email,password,branch,semester,skills,college_id,phone) VALUES (?,?,?,?,?,?,?,?)',
                     (d['name'], d['email'], hash_pw(d['password']), d.get('branch',''), d.get('semester',''),
                      d.get('skills',''), d.get('college_id',''), d.get('phone','')))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'Account created successfully! You can now sign in.'})
    except Exception:
        conn.close()
        return jsonify({'success': False, 'message': 'Email already registered.'})


@app.route('/api/student/login', methods=['POST'])
def student_login():
    d = request.get_json()
    conn = get_db()
    user = conn.execute('SELECT * FROM students WHERE email=? AND password=?', (d['email'], hash_pw(d['password']))).fetchone()
    conn.close()
    if user:
        session['user'] = {'id': user['id'], 'name': user['name'], 'role': 'student', 'email': user['email'],
                           'branch': user['branch'], 'semester': user['semester'], 'skills': user['skills']}
        return jsonify({'success': True, 'name': user['name'], 'role': 'student'})
    return jsonify({'success': False, 'message': 'Invalid email or password.'})


@app.route('/api/coordinator/register', methods=['POST'])
def coordinator_register():
    d = request.get_json()
    conn = get_db()
    try:
        conn.execute('INSERT INTO coordinators (name,email,password,department,employee_id,proof_type,proof_number,verified) VALUES (?,?,?,?,?,?,?,0)',
                     (d['name'], d['email'], hash_pw(d['password']), d.get('department',''), d.get('employee_id',''), d.get('proof_type',''), d.get('proof_number','')))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'Registration submitted! Admin will verify your proof within 24 hours.'})
    except Exception:
        conn.close()
        return jsonify({'success': False, 'message': 'Email already registered.'})


@app.route('/api/coordinator/login', methods=['POST'])
def coordinator_login():
    d = request.get_json()
    conn = get_db()
    user = conn.execute('SELECT * FROM coordinators WHERE email=? AND password=?', (d['email'], hash_pw(d['password']))).fetchone()
    conn.close()
    if user:
        if not user['verified']:
            return jsonify({'success': False, 'message': 'Your account is pending verification. Please wait for admin approval.'})
        session['user'] = {'id': user['id'], 'name': user['name'], 'role': 'coordinator', 'email': user['email']}
        return jsonify({'success': True, 'name': user['name'], 'role': 'coordinator'})
    return jsonify({'success': False, 'message': 'Invalid email or password.'})


@app.route('/api/coordinator/add_competition', methods=['POST'])
def add_competition():
    if not session.get('user') or session['user']['role'] != 'coordinator':
        return jsonify({'success': False, 'message': 'Not authorized.'})
    d = request.get_json()
    conn = get_db()
    conn.execute('''INSERT INTO competitions (title,category,location,date,time,fee,status,branch,semester,teacher,coordinator,coordinator_email,eligibility,recommended_course,rules,description,created_by)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                 (d['title'], d['category'], d['location'], d['date'], d.get('time',''), int(d.get('fee',0)), d.get('status','Open'),
                  d.get('branch','Any'), d.get('semester','All'), d['teacher'], session['user']['name'], session['user'].get('email',''),
                  d.get('eligibility',''), d.get('recommended_course',''), d.get('rules',''), d.get('description',''), session['user']['id']))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Competition added successfully!'})


@app.route('/api/student/upcoming')
def student_upcoming():
    user = session.get('user')
    if not user or user.get('role') != 'student':
        return jsonify([])
    branch = (user.get('branch') or '').lower()
    semester = (user.get('semester') or '').lower()
    skills = [s.strip() for s in (user.get('skills') or '').lower().split(',') if s.strip()]
    conn = get_db()
    rows = conn.execute('SELECT * FROM competitions ORDER BY date ASC').fetchall()
    conn.close()
    ranked = []
    for row in rows:
        item = dict(row)
        score = 0
        text = ' '.join([item.get('title',''), item.get('category',''), item.get('description',''), item.get('eligibility','')]).lower()
        if branch and (item.get('branch','').lower() == branch or item.get('branch','').lower() == 'any'):
            score += 3
        if semester and semester in item.get('semester','').lower():
            score += 2
        for skill in skills:
            if skill and skill in text:
                score += 4
        if item.get('status','').lower() == 'open':
            score += 1
        ranked.append((score, item))
    ranked.sort(key=lambda x: (-x[0], x[1]['date']))
    return jsonify([item for score, item in ranked[:6]])


@app.route('/api/student/register_item', methods=['POST'])
def student_register_item():
    user = session.get('user')
    if not user or user.get('role') != 'student':
        return jsonify({'success': False, 'message': 'Not authorized. Please login as a student.'})
    d = request.get_json()
    item_id = d.get('item_id')
    item_type = d.get('item_type')
    college_id = (d.get('college_id') or '').strip()
    phone = (d.get('phone') or '').strip()
    if not item_id or not item_type:
        return jsonify({'success': False, 'message': 'Invalid request.'})

    import re
    if phone and not re.fullmatch(r'[0-9]{10}', phone):
        return jsonify({'success': False, 'message': 'Phone number must be exactly 10 digits.'})

    conn = get_db()
    existing = conn.execute('SELECT 1 FROM registrations WHERE student_id=? AND item_id=? AND item_type=?', (user['id'], item_id, item_type)).fetchone()
    if existing:
        conn.close()
        return jsonify({'success': False, 'message': f'You are already registered for this {item_type}.'})

    # Save college_id and phone to student record if provided
    if college_id:
        conn.execute('UPDATE students SET college_id=? WHERE id=?', (college_id, user['id']))
    if phone:
        conn.execute('UPDATE students SET phone=? WHERE id=?', (phone, user['id']))

    conn.execute('INSERT INTO registrations (student_id, item_id, item_type) VALUES (?,?,?)', (user['id'], item_id, item_type))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': f'Successfully registered for the {item_type}!'})


@app.route('/api/student/registrations')
def student_registrations():
    user = session.get('user')
    if not user or user.get('role') != 'student':
        return jsonify({'success': False, 'message': 'Not authorized.'})
    conn = get_db()
    
    course_rows = conn.execute('''
        SELECT c.* FROM courses c
        JOIN registrations r ON c.id = r.item_id
        WHERE r.student_id = ? AND r.item_type = 'course'
    ''', (user['id'],)).fetchall()
    
    comp_rows = conn.execute('''
        SELECT c.* FROM competitions c
        JOIN registrations r ON c.id = r.item_id
        WHERE r.student_id = ? AND r.item_type = 'competition'
    ''', (user['id'],)).fetchall()
    
    conn.close()
    
    return jsonify({
        'success': True,
        'courses': [dict(r) for r in course_rows],
        'competitions': [dict(r) for r in comp_rows]
    })



@app.route('/api/feedback', methods=['POST'])
def save_feedback():
    d = request.get_json()
    conn = get_db()
    conn.execute('INSERT INTO feedbacks (name,email,message) VALUES (?,?,?)', (d.get('name',''), d.get('email',''), d.get('message','')))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Feedback submitted successfully. Thank you!'})


@app.route('/api/contact', methods=['POST'])
def save_contact():
    d = request.get_json()
    conn = get_db()
    conn.execute('INSERT INTO contacts (name,email,subject,message) VALUES (?,?,?,?)', (d.get('name',''), d.get('email',''), d.get('subject',''), d.get('message','')))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Your message has been sent. We will contact you soon.'})


@app.route('/api/logout')
def logout():
    session.clear()
    return jsonify({'success': True})


@app.route('/api/session')
def check_session():
    return jsonify(session.get('user', {}))


@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    d = request.get_json()
    if d.get('email') == 'admin@campus.edu' and hash_pw(d.get('password', '')) == hash_pw('adminpass'):
        session['user'] = {'id': 0, 'name': 'Admin', 'role': 'admin', 'email': 'admin@campus.edu'}
        return jsonify({'success': True, 'name': 'Admin', 'role': 'admin'})
    return jsonify({'success': False, 'message': 'Invalid email or password.'})


@app.route('/api/admin/coordinators')
def admin_coordinators():
    user = session.get('user')
    if not user or user.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Not authorized.'})
    conn = get_db()
    rows = conn.execute('SELECT id, name, email, department, employee_id, proof_type, proof_number, verified, created_at FROM coordinators WHERE verified=0').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/admin/verify_coordinator', methods=['POST'])
def verify_coordinator():
    user = session.get('user')
    if not user or user.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Not authorized.'})
    d = request.get_json()
    coord_id = d.get('id')
    if not coord_id:
        return jsonify({'success': False, 'message': 'Coordinator ID required.'})
    conn = get_db()
    conn.execute('UPDATE coordinators SET verified=1 WHERE id=?', (coord_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Coordinator verified successfully.'})


# ── EDIT / DELETE COMPETITIONS (Coordinator + Admin) ──────────────────────────

def notify_registered_students(conn, item_id, item_type, message):
    """Send a notification to all students registered for an item."""
    rows = conn.execute('SELECT student_id FROM registrations WHERE item_id=? AND item_type=?',
                        (item_id, item_type)).fetchall()
    for row in rows:
        conn.execute('INSERT INTO notifications (student_id, message) VALUES (?,?)',
                     (row['student_id'], message))


@app.route('/api/coordinator/edit_competition', methods=['POST'])
def edit_competition():
    user = session.get('user')
    if not user or user.get('role') not in ('coordinator', 'admin'):
        return jsonify({'success': False, 'message': 'Not authorized.'})
    d = request.get_json()
    cid = d.get('id')
    if not cid:
        return jsonify({'success': False, 'message': 'Competition ID required.'})
    conn = get_db()
    conn.execute('''UPDATE competitions SET title=?,category=?,location=?,date=?,time=?,fee=?,
                    status=?,branch=?,semester=?,teacher=?,eligibility=?,recommended_course=?,
                    rules=?,description=? WHERE id=?''',
                 (d.get('title'), d.get('category'), d.get('location'), d.get('date'),
                  d.get('time',''), int(d.get('fee',0)), d.get('status','Open'),
                  d.get('branch','Any'), d.get('semester','All'), d.get('teacher',''),
                  d.get('eligibility',''), d.get('recommended_course',''),
                  d.get('rules',''), d.get('description',''), cid))
    notify_registered_students(conn, cid, 'competition',
        f'📢 Update: The competition "{d.get("title")}" has been updated. Please check the latest details.')
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Competition updated successfully.'})


@app.route('/api/coordinator/delete_competition/<int:cid>', methods=['DELETE'])
def delete_competition(cid):
    user = session.get('user')
    if not user or user.get('role') not in ('coordinator', 'admin'):
        return jsonify({'success': False, 'message': 'Not authorized.'})
    conn = get_db()
    row = conn.execute('SELECT title FROM competitions WHERE id=?', (cid,)).fetchone()
    title = row['title'] if row else 'Unknown'
    notify_registered_students(conn, cid, 'competition',
        f'❌ Notice: The competition "{title}" has been cancelled. Your registration has been removed.')
    conn.execute('DELETE FROM competitions WHERE id=?', (cid,))
    conn.execute('DELETE FROM registrations WHERE item_id=? AND item_type="competition"', (cid,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Competition deleted.'})


# ── ADD / EDIT / DELETE COURSES (Coordinator + Admin) ─────────────────────────

@app.route('/api/coordinator/add_course', methods=['POST'])
def add_course():
    user = session.get('user')
    if not user or user.get('role') not in ('coordinator', 'admin'):
        return jsonify({'success': False, 'message': 'Not authorized.'})
    d = request.get_json()
    if not d.get('title') or not d.get('subject'):
        return jsonify({'success': False, 'message': 'Title and subject are required.'})
    conn = get_db()
    conn.execute('''INSERT INTO courses (title,type,subject,mentor,duration,price,level,description,department,subtopics)
                    VALUES (?,?,?,?,?,?,?,?,?,?)''',
                 (d['title'], d.get('type','Self Learning'), d['subject'], d.get('mentor',''),
                  d.get('duration',''), int(d.get('price',0)), d.get('level','Beginner'),
                  d.get('description',''), d.get('department','General'), d.get('subtopics','')))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Course added successfully.'})


@app.route('/api/coordinator/edit_course', methods=['POST'])
def edit_course():
    user = session.get('user')
    if not user or user.get('role') not in ('coordinator', 'admin'):
        return jsonify({'success': False, 'message': 'Not authorized.'})
    d = request.get_json()
    cid = d.get('id')
    if not cid:
        return jsonify({'success': False, 'message': 'Course ID required.'})
    conn = get_db()
    conn.execute('''UPDATE courses SET title=?,type=?,subject=?,mentor=?,duration=?,price=?,
                    level=?,description=?,department=?,subtopics=? WHERE id=?''',
                 (d.get('title'), d.get('type'), d.get('subject'), d.get('mentor'),
                  d.get('duration'), int(d.get('price',0)), d.get('level'),
                  d.get('description'), d.get('department','General'), d.get('subtopics',''), cid))
    notify_registered_students(conn, cid, 'course',
        f'📢 Update: The course "{d.get("title")}" you enrolled in has been updated. Please check the latest details.')
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Course updated successfully.'})


@app.route('/api/coordinator/delete_course/<int:cid>', methods=['DELETE'])
def delete_course(cid):
    user = session.get('user')
    if not user or user.get('role') not in ('coordinator', 'admin'):
        return jsonify({'success': False, 'message': 'Not authorized.'})
    conn = get_db()
    row = conn.execute('SELECT title FROM courses WHERE id=?', (cid,)).fetchone()
    title = row['title'] if row else 'Unknown'
    notify_registered_students(conn, cid, 'course',
        f'❌ Notice: The course "{title}" has been removed. Your enrollment has been cancelled.')
    conn.execute('DELETE FROM courses WHERE id=?', (cid,))
    conn.execute('DELETE FROM registrations WHERE item_id=? AND item_type="course"', (cid,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Course deleted.'})


# ── REGISTRATIONS LIST (Admin + Coordinator) ──────────────────────────────────

@app.route('/api/admin/all_registrations')
def all_registrations():
    user = session.get('user')
    if not user or user.get('role') not in ('admin', 'coordinator'):
        return jsonify({'success': False, 'message': 'Not authorized.'})
    
    conn = get_db()
    
    comp_query = '''
        SELECT s.name, s.email, s.college_id, s.phone, s.branch, s.semester,
               c.title AS item_title, r.created_at, r.item_type, r.item_id
        FROM registrations r
        JOIN students s ON s.id = r.student_id
        JOIN competitions c ON c.id = r.item_id
        WHERE r.item_type = "competition"
    '''
    course_query = '''
        SELECT s.name, s.email, s.college_id, s.phone, s.branch, s.semester,
               c.title AS item_title, r.created_at, r.item_type, r.item_id
        FROM registrations r
        JOIN students s ON s.id = r.student_id
        JOIN courses c ON c.id = r.item_id
        WHERE r.item_type = "course"
    '''
    
    params = []
    if user['role'] == 'coordinator':
        comp_query += ' AND c.created_by = ?'
        params.append(user['id'])
        course_query += ' AND 1=0'  # Coordinators don't see course registrations
        
    comp_query += ' ORDER BY r.created_at DESC'
    course_query += ' ORDER BY r.created_at DESC'

    comp_rows = conn.execute(comp_query, params).fetchall()
    course_rows = conn.execute(course_query).fetchall() if user['role'] == 'admin' else []
    
    conn.close()
    return jsonify({
        'success': True,
        'competitions': [dict(r) for r in comp_rows],
        'courses': [dict(r) for r in course_rows]
    })


# ── REJECT COORDINATOR (Admin) ────────────────────────────────────────────────

@app.route('/api/admin/reject_coordinator', methods=['POST'])
def reject_coordinator():
    user = session.get('user')
    if not user or user.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Not authorized.'})
    d = request.get_json()
    coord_id = d.get('id')
    if not coord_id:
        return jsonify({'success': False, 'message': 'Coordinator ID required.'})
    conn = get_db()
    conn.execute('DELETE FROM coordinators WHERE id=?', (coord_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Coordinator rejected and removed.'})


# ── NOTIFICATIONS ─────────────────────────────────────────────────────────────

@app.route('/api/student/notifications')
def get_notifications():
    user = session.get('user')
    if not user or user.get('role') != 'student':
        return jsonify([])
    conn = get_db()
    rows = conn.execute(
        'SELECT * FROM notifications WHERE student_id=? ORDER BY created_at DESC LIMIT 20',
        (user['id'],)).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/student/notifications/read', methods=['POST'])
def mark_notifications_read():
    user = session.get('user')
    if not user or user.get('role') != 'student':
        return jsonify({'success': False})
    conn = get_db()
    conn.execute('UPDATE notifications SET is_read=1 WHERE student_id=?', (user['id'],))
    conn.commit()
    conn.close()
    return jsonify({'success': True})


@app.route('/api/assistant', methods=['POST'])
def assistant():
    d = request.get_json()
    msg = d.get('message', '').lower()
    if 'hackathon' in msg or 'code' in msg or 'coding' in msg or 'hac' in msg:
        reply = '🏆 Best match: CodeSprint Kerala in Kochi. Free entry, open for CSE S4-S8. Recommended course: Hackathon Starter Path.'
    elif 'dance' in msg:
        reply = '💃 Best match: Rhythm Clash in Thrissur. Entry fee ₹150. Selection based on audition. Course: Stage Performance Clinic.'
    elif 'music' in msg or 'band' in msg or 'sing' in msg:
        reply = '🎵 Best match: Battle of Bands in Kottayam. Entry fee ₹200. Course: Stage Performance Clinic.'
    elif 'design' in msg or 'ui' in msg or 'figma' in msg:
        reply = '🎨 Best match: UI Design Jam in Ernakulam. Entry fee ₹100. Course: Design Sprint Basics.'
    elif 'speaking' in msg or 'speech' in msg:
        reply = '🎤 Best match: SpeakUp Challenge in Kochi. Great for speaking skill and presentation confidence.'
    elif 'writing' in msg or 'essay' in msg:
        reply = '✍️ Best match: Creative Writing Cup in Thrissur. Original writing only, theme announced at venue.'
    elif 'acting' in msg or 'drama' in msg:
        reply = '🎭 Best match: Stage Acting Fest in Ernakulam. Team performance with audition and stage props allowed.'
    elif 'kochi' in msg or 'ernakulam' in msg:
        reply = '📍 In Kochi/Ernakulam: CodeSprint Kerala, UI Design Jam, SpeakUp Challenge, and Stage Acting Fest.'
    elif 'free' in msg or 'no fee' in msg:
        reply = '💰 Free competitions: CodeSprint Kerala is completely free to join.'
    elif 'course' in msg or 'learn' in msg:
        reply = '📚 Available courses: Hackathon Starter Path, Stage Performance Clinic, Presentation and Pitching, Design Sprint Basics, DSA, ML Foundations and more!'
    else:
        reply = '👋 Ask me about competitions by skill like hackathon, dance, music, speaking, writing, acting, or by location and course.'
    return jsonify({'reply': reply})


if __name__ == '__main__':
    init_db()
    app.run(debug=True)