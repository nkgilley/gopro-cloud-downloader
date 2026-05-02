import os
import threading
import requests
import shutil
from flask import Flask, render_template, jsonify, request, Response
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv
from models import db, Media
from gopro_api import GoProAPI
from datetime import datetime

load_dotenv()

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///gopro_media.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

DOWNLOAD_DIR = os.getenv('DOWNLOAD_DIR', './downloads')
if not os.path.exists(DOWNLOAD_DIR):
    os.makedirs(DOWNLOAD_DIR)

def get_api():
    return GoProAPI(os.getenv('AUTH_TOKEN'), os.getenv('USER_ID'))

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/sync')
def sync_media():
    api = get_api()
    try:
        new_count = 0
        page = 1
        total_pages = 1
        
        while page <= total_pages:
            data = api.list_media(page=page)
            media_list = data.get('_embedded', {}).get('media', [])
            total_pages = data.get('_pages', {}).get('total_pages', 1)
            
            for item in media_list:
                media_id = item['id']
                existing = Media.query.get(media_id)
                
                thumb_url = f"/api/thumbnail/{media_id}"
                
                if not existing:
                    try:
                        created_at = datetime.strptime(item['created_at'], '%Y-%m-%dT%H:%M:%SZ')
                    except:
                        created_at = datetime.utcnow()
                    
                    new_media = Media(
                        id=media_id,
                        filename=item.get('filename'),
                        content_title=item.get('content_title'),
                        file_size=item.get('file_size'),
                        file_extension=item.get('file_extension'),
                        type=item.get('type'),
                        created_at=created_at,
                        thumbnail_url=thumb_url,
                        status='pending'
                    )
                    db.session.add(new_media)
                    new_count += 1
                else:
                    # Update metadata for existing items
                    existing.content_title = item.get('content_title')
                    existing.file_size = item.get('file_size')
                    if item.get('filename') and (not existing.filename or existing.filename == media_id):
                        existing.filename = item.get('filename')
                    if item.get('file_extension'):
                        existing.file_extension = item.get('file_extension')
                        
                    if not existing.thumbnail_url or existing.thumbnail_url.startswith('http'):
                        existing.thumbnail_url = thumb_url
            
            db.session.commit()
            page += 1
            
        return jsonify({'status': 'success', 'new_items': new_count})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/stats')
def get_stats():
    total_media = Media.query.count()
    pending_media = Media.query.filter(Media.status != 'downloaded').all()
    total_size = sum(m.file_size or 0 for m in pending_media)
    
    # Check disk space
    try:
        total, used, free = shutil.disk_usage(DOWNLOAD_DIR)
    except:
        total, used, free = 0, 0, 0
    
    return jsonify({
        'total_items': total_media,
        'pending_items': len(pending_media),
        'pending_size_bytes': total_size,
        'free_space_bytes': free,
        'has_space': free > (total_size * 1.1)
    })

@app.route('/api/download_all', methods=['POST'])
def download_all():
    pending = Media.query.filter(Media.status != 'downloaded').all()
    if not pending:
        return jsonify({'status': 'success', 'message': 'Nothing to download'})
    
    total_size = sum(m.file_size or 0 for m in pending)
    try:
        _, _, free = shutil.disk_usage(DOWNLOAD_DIR)
    except:
        free = 0
    
    if free < (total_size * 1.1):
        return jsonify({
            'status': 'error', 
            'message': f'Not enough space! Need {total_size/1024/1024/1024:.1f}GB but only have {free/1024/1024/1024:.1f}GB free.'
        }), 400

    def bulk_worker():
        # Get list of IDs so we don't hold the query object open
        pending_ids = [m.id for m in pending]
        for mid in pending_ids:
            with app.app_context():
                m = Media.query.get(mid)
                if m.status != 'downloaded':
                    download_worker(mid)
    
    thread = threading.Thread(target=bulk_worker)
    thread.start()
    return jsonify({'status': 'success', 'message': f'Started downloading {len(pending)} items'})

@app.route('/api/settings', methods=['GET', 'POST'])
def handle_settings():
    env_path = os.path.join(os.path.dirname(__file__), '.env')
    
    if request.method == 'GET':
        # Load current settings from .env
        settings = {
            'AUTH_TOKEN': os.getenv('AUTH_TOKEN', ''),
            'USER_ID': os.getenv('USER_ID', ''),
            'DOWNLOAD_DIR': os.getenv('DOWNLOAD_DIR', ''),
            'DATABASE_URL': os.getenv('DATABASE_URL', 'sqlite:///gopro_media.db')
        }
        return jsonify(settings)
    
    # POST: Save settings
    data = request.json
    new_settings = {
        'AUTH_TOKEN': data.get('AUTH_TOKEN', ''),
        'USER_ID': data.get('USER_ID', ''),
        'DOWNLOAD_DIR': data.get('DOWNLOAD_DIR', ''),
        'DATABASE_URL': data.get('DATABASE_URL', 'sqlite:///gopro_media.db')
    }
    
    try:
        with open(env_path, 'w') as f:
            for key, value in new_settings.items():
                f.write(f'{key}="{value}"\n')
        
        # Update current environment so changes take effect without immediate restart
        for key, value in new_settings.items():
            os.environ[key] = value
            
        return jsonify({'status': 'success', 'message': 'Settings saved! Please restart the app for full effect.'})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/debug/<media_id>')
def debug_media(media_id):
    api = get_api()
    url = f"{api.base_url}/media/{media_id}"
    resp = requests.get(url, headers=api.headers)
    return jsonify(resp.json())

@app.route('/api/debug_download/<media_id>')
def debug_download(media_id):
    api = get_api()
    url = f"{api.base_url}/media/{media_id}/download"
    resp = requests.get(url, headers=api.headers)
    return jsonify(resp.json())

@app.route('/api/thumbnail/<media_id>')
def get_thumbnail(media_id):
    api = get_api()
    try:
        # 1. Try variations metadata from /download
        url = f"{api.base_url}/media/{media_id}/download"
        resp = requests.get(url, headers=api.headers)
        if resp.status_code == 200:
            data = resp.json()
            embedded = data.get('_embedded', {})
            
            # Check for sprites (often the only JPG for old videos)
            sprites = embedded.get('sprites', [])
            if sprites and isinstance(sprites, list):
                sprite_url = sprites[0].get('urls', [None])[0] or sprites[0].get('heads', [None])[0]
                if sprite_url:
                    r = requests.get(sprite_url, stream=True, timeout=10)
                    if r.status_code == 200:
                        return Response(r.iter_content(chunk_size=8192), content_type=r.headers.get('Content-Type'))

            # Check for any variation that looks like an image
            variations = embedded.get('variations', []) + data.get('variations', [])
            if isinstance(variations, list):
                for v in variations:
                    v_url = v.get('url') or v.get('head')
                    if v_url and ('.jpg' in v_url.lower() or '.png' in v_url.lower()):
                        r = requests.get(v_url, stream=True, timeout=10)
                        if r.status_code == 200:
                            return Response(r.iter_content(chunk_size=8192), content_type=r.headers.get('Content-Type'))

        # 2. Authenticated direct patterns as a last resort
        direct_patterns = [
            f"{api.base_url}/media/{media_id}/previews/thumbnail.jpg?access_token={api.auth_token}",
            f"{api.base_url}/media/{media_id}/previews/poster.jpg?access_token={api.auth_token}",
        ]
        
        for p in direct_patterns:
            r = requests.get(p, headers=api.headers, stream=True, timeout=5)
            if r.status_code == 200:
                return Response(r.iter_content(chunk_size=8192), content_type=r.headers.get('Content-Type'))

    except Exception as e:
        print(f"DEBUG: Exception in get_thumbnail: {e}")
            
    return "Not Found", 404

@app.route('/api/media')
def list_media():
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 24, type=int)
    sort_by = request.args.get('sort_by', 'created_at')
    order = request.args.get('order', 'desc')
    
    # Map sort keys to model columns
    sort_map = {
        'date': Media.created_at,
        'name': Media.content_title,
        'size': Media.file_size,
        'status': Media.status,
        'created_at': Media.created_at
    }
    
    sort_column = sort_map.get(sort_by, Media.created_at)
    if order == 'desc':
        sort_expr = sort_column.desc()
    else:
        sort_expr = sort_column.asc()

    media_query = Media.query.order_by(sort_expr)
    pagination = media_query.paginate(page=page, per_page=per_page, error_out=False)
    
    return jsonify({
        'items': [m.to_dict() for m in pagination.items],
        'total': pagination.total,
        'pages': pagination.pages,
        'has_next': pagination.has_next
    })

def download_worker(media_id):
    with app.app_context():
        media = Media.query.get(media_id)
        if not media:
            return

        try:
            print(f"DEBUG: Starting download for {media_id}...")
            media.status = 'downloading'
            db.session.commit()

            api = get_api()
            url, api_filename = api.get_download_url(media_id)

            if not url:
                print(f"DEBUG: Error - Could not find download URL for {media_id}")
                raise Exception("Could not find download URL")

            print(f"DEBUG: Found download URL: {url.split('?')[0]}")
            
            # Better filename logic
            date_to_use = media.created_at
            date_str = date_to_use.strftime('%Y-%m-%d')
            
            raw_base = api_filename or media.content_title or media.filename
            
            if not raw_base or raw_base == media_id:
                if 'MultiClipEdit' in (media.type or ''):
                    raw_base = f"Edit_{media_id}"
                else:
                    raw_base = f"GoPro_{media_id}"
            
            clean_base = os.path.splitext(raw_base)[0]
            
            m_type = (media.type or '').lower()
            if 'video' in m_type or 'multiclipedit' in m_type:
                ext = 'mp4'
            elif 'photo' in m_type:
                ext = 'jpg'
            else:
                api_ext = os.path.splitext(api_filename)[1].replace('.', '').lower() if api_filename else None
                ext = api_ext or (media.file_extension or 'mp4').lower()
                if ext == 'json': ext = 'mp4'
            
            filename = f"{date_str}_{clean_base}.{ext}"
            local_path = os.path.join(DOWNLOAD_DIR, filename)
            
            print(f"DEBUG: Downloading to {local_path}...")
            response = requests.get(url, stream=True, timeout=30)
            response.raise_for_status()
            
            with open(local_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            print(f"DEBUG: Download complete for {media_id}")
            media.status = 'downloaded'
            media.local_path = local_path
            db.session.commit()
        except Exception as e:
            print(f"DEBUG: Download worker failed for {media_id}: {e}")
            import traceback
            traceback.print_exc()
            media.status = 'error'
            media.error_message = str(e)
            db.session.commit()

@app.route('/api/download/<media_id>', methods=['POST'])
def start_download(media_id):
    media = Media.query.get(media_id)
    if not media:
        return jsonify({'status': 'error', 'message': 'Media not found'}), 404
    
    thread = threading.Thread(target=download_worker, args=(media_id,))
    thread.start()
    return jsonify({'status': 'success', 'message': 'Download started'})

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5001)
