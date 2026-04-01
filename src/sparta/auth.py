from functools import wraps
from flask import session, redirect, url_for, request
from authlib.integrations.flask_client import OAuth
import os
import time



#
# Errors are NOT real, they are merely IDE type checker limitations.
#




# Development Mode - disabled by default for publication / production use.
DEV_MODE = os.environ.get('SPARTA_DEV_MODE', '0').strip().lower() in {'1', 'true', 'yes', 'on'}
DEV_USER = {
    'sub': os.environ.get('SPARTA_DEV_USER_SUB', 'sparta-dev-user'),
    'name': os.environ.get('SPARTA_DEV_USER_NAME', 'SPARTA Developer'),
    'email': os.environ.get('SPARTA_DEV_USER_EMAIL', 'devnull@example.com'),
    'preferred_username': os.environ.get('SPARTA_DEV_USER_USERNAME', 'sparta-dev')
}

def init_auth(server):
    original_wsgi_app = server.wsgi_app
    
    oauth = OAuth(server)
    
    oauth.register(
        name='cern',
        server_metadata_url='/app/',
        server_metadata_urlREAL='https://auth.cern.ch/auth/realms/cern/.well-known/openid-configuration',
        client_id=os.environ.get('CERN_CLIENT_ID'),
        client_secret=os.environ.get('CERN_CLIENT_SECRET'),
        client_kwargs={
            'scope': 'openid email profile'
        }
    )
    
    @server.route('/login')
    def login():
        state = os.urandom(16).hex() 
        session['oauth_state'] = state 
        
        nonce = str(time.time())
        session['oauth_nonce'] = nonce
        
        
        redirect_uri = url_for('callback', _external=True, _scheme='https')        
        
        return oauth.cern.authorize_redirect(
            redirect_uri=redirect_uri,
            state=state,
            nonce=nonce
        )
    
    @server.route('/callback')
    def callback():
        try:
            expected_state = session.pop('oauth_state', None)
            nonce = session.pop('oauth_nonce', None)
            
            token = oauth.cern.authorize_access_token(expected_state=expected_state)
            
            user_info = oauth.cern.parse_id_token(token, nonce=nonce)
            session['user'] = user_info
            return redirect('/app/')
        except Exception as e:
            import traceback
            print(f"Auth callback error: {str(e)}")
            print(traceback.format_exc())
            return f"Authentication error: {str(e)}", 400
    
    @server.route('/logout')
    def logout():
        session.pop('user', None)
        
        # In DEV_MODE, just redirect to root (which will auto-login again)
        if DEV_MODE:
            return redirect('/')
        
        try:
            logout_endpoint = oauth.cern.load_server_metadata().get('end_session_endpoint')
            
            if logout_endpoint:
                redirect_uri = url_for('index', _external=True, _scheme='https')
                full_logout_url = f"{logout_endpoint}?redirect_uri={redirect_uri}"
                return redirect(full_logout_url)
        except Exception as e:
            print(f"Error during CERN logout: {str(e)}")
        
        return redirect('/')
    
    def auth_middleware():
        def middleware(environ, start_response):
            path_info = environ.get('PATH_INFO', '')
            
            # In DEV_MODE, auto-login with fake user
            if DEV_MODE:
                with server.request_context(environ):
                    if 'user' not in session:
                        session['user'] = DEV_USER
                        print(f"[DEV MODE] Auto-logged in as: {DEV_USER['name']}")
                return original_wsgi_app(environ, start_response)
            
            public_paths = ['/login', '/callback', '/logout', '/', '/static/', '/debug/']
            if any(path_info.startswith(prefix) for prefix in public_paths):
                return original_wsgi_app(environ, start_response)
            
            if path_info.startswith('/app/') or path_info.startswith('/projects') or path_info.startswith('/api/'):
                with server.request_context(environ):
                    if 'user' not in session:
                        headers = [('Location', '/login'), ('Content-Type', 'text/html')]
                        start_response('302 Found', headers)
                        return [b'Redirecting to login...']
            
            return original_wsgi_app(environ, start_response)
        
        return middleware
    
    return auth_middleware
