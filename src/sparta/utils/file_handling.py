import base64
import io
import os
import tempfile

def decode_upload(contents):
    content_type, content_string = contents.split(',')
    return base64.b64decode(content_string)

def save_temp_file(decoded_content, filename):
    temp_filename = 'temp_' + filename
    
    try:
        with open(temp_filename, 'wb') as temp_file:
            temp_file.write(decoded_content)
        return temp_filename
    except Exception as e:
        raise IOError(f"Failed to save temporary file: {str(e)}")

def cleanup_temp_file(filename):
    if os.path.exists(filename):
        try:
            os.remove(filename)
        except Exception as e:
            print(f"Warning: Failed to remove temporary file {filename}: {str(e)}")

def handle_uploaded_file(contents, filename):
    if contents is None or filename is None:
        return None
        
    try:
        decoded = decode_upload(contents)
        
        temp_filename = save_temp_file(decoded, filename)
        
        return temp_filename
    except Exception as e:
        raise IOError(f"Failed to process uploaded file: {str(e)}")