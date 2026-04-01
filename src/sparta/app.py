import dash
from dash import html, dcc, dash_table
from flask import Flask, render_template, session, redirect, request, jsonify, url_for
from flask_session import Session
import os
import sqlite3
from datetime import datetime
from werkzeug.middleware.proxy_fix import ProxyFix

from .layout import create_layout
from .paths import ASSETS_DIR, DB_PATH, FLASK_SESSION_DIR, STATIC_DIR, TEMPLATES_DIR


#
# Errors are NOT real, they are merely IDE type checker limitations.
#




os.environ['FLASK_ENV'] = 'production'
os.environ['FLASK_DEBUG'] = '0'

server = Flask(__name__, 
              template_folder=str(TEMPLATES_DIR),
              static_folder=str(STATIC_DIR))

server.config['ENV'] = 'production'
server.config['DEBUG'] = False
server.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-key-for-testing')
server.config['SESSION_TYPE'] = 'filesystem'
server.config['SESSION_FILE_DIR'] = str(FLASK_SESSION_DIR)
server.config['SESSION_PERMANENT'] = False
server.config['SESSION_USE_SIGNER'] = True
server.config['PREFERRED_URL_SCHEME'] = 'https'

Session(server)
from .auth import init_auth
from .database import DB_PATH, init_db, get_user_projects, get_project, update_project, create_project

auth_middleware = init_auth(server)

init_db()
server.wsgi_app = ProxyFix(server.wsgi_app, x_proto=1)


# DEVELOPER MODE: Allow running without authentication
@server.route('/')
def index():
    if 'user' not in session:
        from .auth import DEV_MODE, DEV_USER
        if DEV_MODE:
            session['user'] = DEV_USER
    
    if 'user' in session:
        return redirect('/projects')
    return render_template('index.html')

@server.route('/projects')
def projects_page():
    if 'user' not in session:
        from .auth import DEV_MODE, DEV_USER
        if DEV_MODE:
            session['user'] = DEV_USER
        else:
            return redirect('/login')
    
    user_id = session['user'].get('sub')
    projects = get_user_projects(user_id)
    
    return render_template('projects.html', 
                          user=session['user'], 
                          projects=projects)




app = dash.Dash(__name__, 
               server=server, 
               routes_pathname_prefix='/app/',
               requests_pathname_prefix=os.environ.get('URL_BASE_PATHNAME', '/app/'),
               assets_folder=str(ASSETS_DIR))

def serve_layout():
    return create_layout()

app.layout = serve_layout

from .callbacks import register_callbacks
register_callbacks(app)

server.wsgi_app = auth_middleware()

@server.route('/api/projects', methods=['POST'])
def create_project_api():
    if 'user' not in session:
        return jsonify({'error': 'Not authorized'}), 401
    
    user_id = session['user'].get('sub')
    data = request.json
    
    if not data or not data.get('name'):
        return jsonify({'error': 'Project name is required'}), 400
    
    request_id = request.headers.get('X-Request-ID', '')
    print(f"API: Creating project for user {user_id}: {data.get('name')} (Request ID: {request_id})")
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('SELECT id FROM projects WHERE user_id = ? AND name = ?', 
                     (user_id, data.get('name')))
        existing = cursor.fetchone()
        conn.close()
        
        if existing:
            print(f"Project with name '{data.get('name')}' already exists for user {user_id}")
            return jsonify({
                'id': existing[0], 
                'success': True, 
                'message': 'Project already exists'
            })
        
        project_id = create_project(
            user_id,
            data.get('name'),
            data.get('description', ''),
            data.get('data', {})
        )
        
        return jsonify({'id': project_id, 'success': True})
    except Exception as e:
        print(f"Error creating project: {str(e)}")
        return jsonify({'error': str(e)}), 500
    
@server.route('/api/projects/<int:project_id>', methods=['GET', 'PUT', 'DELETE'])
def project_api(project_id):
    if 'user' not in session:
        return jsonify({'error': 'Not authorized'}), 401
    
    if request.method == 'GET':
        project = get_project(project_id)
        if not project:
            return jsonify({'error': 'Project not found'}), 404
        if project['user_id'] != session['user'].get('sub'):
            return jsonify({'error': 'Not authorized to access this project'}), 403
        return jsonify(project)
    
    elif request.method == 'PUT':
        project = get_project(project_id)
        if not project:
            return jsonify({'error': 'Project not found'}), 404
        if project['user_id'] != session['user'].get('sub'):
            return jsonify({'error': 'Not authorized to modify this project'}), 403
        
        data = request.json
        update_project(
            project_id,
            name=data.get('name'),
            description=data.get('description'),
            data=data.get('data')
        )
        return jsonify({'success': True})
    
    elif request.method == 'DELETE':
        project = get_project(project_id)
        if not project:
            return jsonify({'error': 'Project not found'}), 404
        if project['user_id'] != session['user'].get('sub'):
            return jsonify({'error': 'Not authorized to delete this project'}), 403
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('DELETE FROM projects WHERE id = ?', (project_id,))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True})

@server.route('/api/user-info')
def get_user_info():
    if 'user' not in session:
        return jsonify({'loggedIn': False}), 200
    
    return jsonify({
        'loggedIn': True,
        'name': session['user'].get('name', session['user'].get('preferred_username', 'User')),
        'userId': session['user'].get('sub')
    })

@server.route('/debug/redirect-uri')
def debug_redirect_uri():
    from flask import url_for
    redirect_uri = url_for('callback', _external=True, _scheme='https' if request.is_secure else 'http')
    return f"Redirect URI would be: {redirect_uri}"

@server.route('/projects/<int:project_id>')
def project_page(project_id):
    if 'user' not in session:
        return redirect('/login')
    
    user_id = session['user'].get('sub')
    project = get_project(project_id)
    
    if not project or project.get('user_id') != user_id:
        return redirect('/projects')
    
    analyses = []
    if project.get('data') and project['data'].get('analyses'):
        for key, analysis in project['data']['analyses'].items():
            analyses.append({
                'id': key,
                'type': analysis.get('type', 'unknown'),
                'filename': analysis.get('filename', 'Unnamed'),
                'date': analysis.get('date', project.get('updated_at'))
            })
    
    return render_template('project_view.html', 
                         user=session['user'], 
                         project=project,
                         analyses=analyses)#

@server.route('/api/projects/<int:project_id>/analyses/<analysis_id>', methods=['DELETE'])
def delete_analysis(project_id, analysis_id):
    if 'user' not in session:
        return jsonify({'error': 'Not authorized'}), 401
    
    project = get_project(project_id)
    if not project:
        return jsonify({'error': 'Project not found'}), 404
    
    if project['user_id'] != session['user'].get('sub'):
        return jsonify({'error': 'Not authorized to modify this project'}), 403
    
    if not project.get('data') or not project['data'].get('analyses') or analysis_id not in project['data']['analyses']:
        return jsonify({'error': 'Analysis not found'}), 404
    
    project_data = project.get('data', {})
    analyses = project_data.get('analyses', {})
    analyses.pop(analysis_id, None)
    
    update_project(project_id, data=project_data)
    
    return jsonify({'success': True})

@server.route('/api/save_plot', methods=['POST'])
def save_plot():
    try:
        from .utils.analysis_cache import get_cached_analysis
        from .utils.plotting import save_plot_as_image
        
        data = request.json
        plot_type = data.get('plot_type', 'plot')
        format = data.get('format', 'png')

        context = session.get('current_result_context')
        if not context:
            return jsonify({'success': False, 'error': 'No analysis loaded'})

        context_type = context.get('type')
        if context_type == 'comparison':
            comparison_keys = context.get('cache_keys', {})
            result1 = get_cached_analysis(comparison_keys.get('left'))
            result2 = get_cached_analysis(comparison_keys.get('right'))
            if result1 is None or result2 is None:
                return jsonify({'success': False, 'error': 'Cached comparison data expired'})

            if plot_type == 'comparison_s':
                from .utils.plotting import create_comparison_s_plot
                fig = create_comparison_s_plot(result1, result2)
            elif plot_type == 'comparison_impedance':
                from .utils.plotting import create_comparison_impedance_plot
                fig = create_comparison_impedance_plot(result1, result2)
            else:
                return jsonify({'success': False, 'error': 'Unknown comparison plot type'})
        else:
            cache_key = context.get('cache_key')
            result = get_cached_analysis(cache_key)
            if result is None:
                return jsonify({'success': False, 'error': 'Cached analysis expired'})

            if plot_type == 's_parameter':
                from .utils.plotting import create_s_parameter_plot
                fig = create_s_parameter_plot(result)
            elif plot_type == 'impedance':
                from .utils.plotting import create_impedance_plot
                fig = create_impedance_plot(result)
            elif plot_type == 'tx_parameter':
                from .utils.plotting import create_tx_parameter_plot
                fig = create_tx_parameter_plot(result)
            elif plot_type == 'tx_s21':
                from .utils.plotting import create_tx_s21_detail_plot
                fig = create_tx_s21_detail_plot(result)
            elif plot_type == 'tx_s11_s22':
                from .utils.plotting import create_tx_s11_s22_plot
                fig = create_tx_s11_s22_plot(result)
            elif plot_type.startswith('mode_'):
                mode_idx = int(plot_type.split('_')[1])
                mode_indices = result['mode_indices']
                if mode_idx >= len(mode_indices):
                    return jsonify({'success': False, 'error': 'Invalid mode index'})
                idx = int(mode_indices[mode_idx])
                window = 50
                start_idx = max(0, idx - window)
                end_idx = min(len(result['freq_hz']) - 1, idx + window)
                from .utils.plotting import create_detailed_mode_plots
                fig = create_detailed_mode_plots(result, idx, start_idx, end_idx)
            elif plot_type.startswith('tx_mode_'):
                mode_idx = int(plot_type.split('_')[2])
                mode_indices = result['mode_indices']
                if mode_idx >= len(mode_indices):
                    return jsonify({'success': False, 'error': 'Invalid mode index'})
                idx = int(mode_indices[mode_idx])
                window = 50
                start_idx = max(0, idx - window)
                end_idx = min(len(result['freq_hz']) - 1, idx + window)
                from .utils.plotting import create_tx_mode_details
                fig = create_tx_mode_details(result, idx, start_idx, end_idx)
            else:
                return jsonify({'success': False, 'error': 'Unknown plot type'})

        filename = f"{plot_type}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        file_path = save_plot_as_image(fig, filename, format)
        if not file_path:
            return jsonify({'success': False, 'error': 'Failed to save plot'})
        file_url = url_for('static', filename=f'output/{os.path.basename(file_path)}')

        return jsonify({
            'success': True,
            'file_url': file_url,
            'filename': os.path.basename(file_path)
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        })
    
def main():
    os.makedirs(FLASK_SESSION_DIR, exist_ok=True)
    port = int(os.environ.get('PORT', 8050))
    debug = False
    print(f"Starting server in PRODUCTION mode on port {port}")
    server.run(host='0.0.0.0', port=port, debug=debug)


if __name__ == '__main__':
    main()
