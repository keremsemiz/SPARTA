from datetime import datetime
import json
import sqlite3

from .paths import DB_PATH


def _connect():
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = _connect()
    cursor = conn.cursor()
    
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='projects'")
    if not cursor.fetchone():
        cursor.execute('''
        CREATE TABLE projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            name TEXT NOT NULL,
            description TEXT,
            data TEXT,
            created_at TEXT,
            updated_at TEXT
        )
        ''')
    else:
        try:
            cursor.execute("SELECT updated_at FROM projects LIMIT 1")
        except sqlite3.OperationalError:
            cursor.execute("ALTER TABLE projects ADD COLUMN updated_at TEXT")
            current_time = datetime.now().isoformat()
            cursor.execute("UPDATE projects SET updated_at = ?", (current_time,))
            print("Added missing 'updated_at' column to projects table")
    
    conn.commit()
    conn.close()

def create_project(user_id, name, description, data=None):
    print(f"Creating project: {name} for user {user_id}")
    
    conn = _connect()
    cursor = conn.cursor()
    
    now = datetime.now().isoformat()
    
    project_data = {}
    if data:
        if 'analyses' in data:
            project_data = data
        elif 'analysis' in data:
            analysis_id = data.get('analysis_id', 'default')
            analysis_data = data['analysis']
            if 'date' not in analysis_data:
                analysis_data['date'] = now
            project_data = {'analyses': {analysis_id: analysis_data}}
    
    cursor.execute(
        'INSERT INTO projects (user_id, name, description, data, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)',
        (user_id, name, description, json.dumps(project_data), now, now)
    )
    project_id = cursor.lastrowid
    
    conn.commit()
    conn.close()
    
    print(f"Created project with ID: {project_id}, data: {project_data}")
    return project_id

def update_project(project_id, name=None, description=None, data=None):
    conn = _connect()
    cursor = conn.cursor()
    
    if data is not None and isinstance(data, dict):
        cursor.execute('SELECT data FROM projects WHERE id = ?', (project_id,))
        result = cursor.fetchone()
        if result and result[0]:
            try:
                current_data = json.loads(result[0])
                if 'analyses' in data and isinstance(data['analyses'], dict):
                    if not isinstance(current_data, dict):
                        current_data = {}
                    current_data['analyses'] = data['analyses']
                    data = current_data
            except json.JSONDecodeError:
                pass
    
    update_parts = []
    params = []
    
    if name is not None:
        update_parts.append('name = ?')
        params.append(name)
    
    if description is not None:
        update_parts.append('description = ?')
        params.append(description)
    
    if data is not None:
        update_parts.append('data = ?')
        params.append(json.dumps(data))
    
    now = datetime.now().isoformat()
    update_parts.append('updated_at = ?')
    params.append(now)
    
    params.append(project_id)
    
    cursor.execute(
        f'UPDATE projects SET {", ".join(update_parts)} WHERE id = ?',
        tuple(params)
    )
    
    conn.commit()
    conn.close()

def get_project(project_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        'SELECT id, user_id, name, description, data, created_at, updated_at FROM projects WHERE id = ?',
        (project_id,)
    )
    result = cursor.fetchone()
    conn.close()
    
    if result:
        data_str = result[4]
        try:
            data = json.loads(data_str) if data_str else {}
            
            if 'analysis' in data and 'analyses' not in data:
                data['analyses'] = {'default': data['analysis']}
            
        except json.JSONDecodeError:
            data = {}
            
        return {
            'id': result[0],
            'user_id': result[1],
            'name': result[2],
            'description': result[3],
            'data': data,
            'created_at': result[5],
            'updated_at': result[6]
        }
    
    return None

def get_user_projects(user_id):
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute(
        'SELECT id, name, description, data, created_at, updated_at FROM projects WHERE user_id = ? ORDER BY updated_at DESC',
        (user_id,)
    )
    results = cursor.fetchall()
    conn.close()
    
    projects = []
    for result in results:
        data_str = result[3]
        try:
            data = json.loads(data_str) if data_str else {}
            
            has_analysis = False
            if 'analysis' in data:
                has_analysis = True
            elif 'analyses' in data and data['analyses']:
                has_analysis = True
            
            analysis_summary = None
            if 'analyses' in data and data['analyses']:
                first_key = next(iter(data['analyses']))
                first_analysis = data['analyses'][first_key]
                analysis_summary = {
                    'type': first_analysis.get('type', 'unknown'),
                    'filename': first_analysis.get('filename', 'Unnamed file'),
                    'date': first_analysis.get('date', result[5])
                }
            elif 'analysis' in data:
                analysis_summary = {
                    'type': data['analysis'].get('type', 'unknown'),
                    'filename': data['analysis'].get('filename', 'Unnamed file'),
                    'date': data['analysis'].get('date', result[5])
                }
                
        except json.JSONDecodeError:
            data = {}
            has_analysis = False
            analysis_summary = None
            
        projects.append({
            'id': result[0],
            'name': result[1],
            'description': result[2],
            'has_analysis': has_analysis,
            'analysis_summary': analysis_summary,
            'created_at': result[4],
            'updated_at': result[5]
        })
    
    return projects
