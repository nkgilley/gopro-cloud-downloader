import requests
import os

class GoProAPI:
    def __init__(self, auth_token, user_id):
        self.auth_token = auth_token
        self.user_id = user_id
        self.base_url = "https://api.gopro.com"
        self.headers = {
            "Authorization": f"Bearer {self.auth_token}",
            "Accept": "application/vnd.gopro.jk.media+json; version=2.0.0"
        }

    def list_media(self, page=1, per_page=100):
        url = f"{self.base_url}/media/search"
        params = {
            "page": page,
            "per_page": per_page
        }
        print(f"DEBUG: Requesting {url} with params {params}")
        response = requests.get(url, headers=self.headers, params=params)
        print(f"DEBUG: Status Code: {response.status_code}")
        response.raise_for_status()
        return response.json()

    def get_variations(self, media_id):
        # Fetch the full metadata for variations
        url = f"{self.base_url}/media/{media_id}"
        response = requests.get(url, headers=self.headers)
        response.raise_for_status()
        return response.json()

    def get_download_url(self, media_id):
        # First try the standard download endpoint
        url = f"{self.base_url}/media/{media_id}/download"
        print(f"DEBUG: Fetching download URL from {url}")
        try:
            response = requests.get(url, headers=self.headers)
            print(f"DEBUG: Download API Status: {response.status_code}")
            if response.status_code == 200:
                data = response.json()
                
                filename = data.get('filename')
                download_url = None
                
                # Case 1: List of variations (Standard)
                if isinstance(data, list):
                    source = next((item for item in data if item.get('label') in ['source', 'baked_source']), data[0])
                    download_url = source.get('url')
                
                # Case 2: Dictionary with _embedded (Newer/Older formats)
                elif isinstance(data, dict):
                    embedded = data.get('_embedded', {})
                    variations = embedded.get('variations', [])
                    source = next((v for v in variations if v.get('label') in ['source', 'baked_source']), None)
                    if source and source.get('url'):
                        download_url = source.get('url')
                    else:
                        files = embedded.get('files', [])
                        if files and files[0].get('url'):
                            download_url = files[0].get('url')
                    
                    if not download_url:
                        download_url = data.get('url') or data.get('source_url') or data.get('download_url')
                
                elif isinstance(data, str):
                    download_url = data

                # If filename is still empty, try to extract it from the URL
                if not filename and download_url:
                    from urllib.parse import urlparse, parse_qs, unquote
                    try:
                        parsed_url = urlparse(download_url)
                        params = parse_qs(parsed_url.query)
                        content_disp = params.get('response-content-disposition', [None])[0]
                        if content_disp and 'filename=' in content_disp:
                            filename = content_disp.split('filename=')[1].split(';')[0].strip('"')
                            filename = unquote(filename)
                    except Exception as e:
                        print(f"DEBUG: Error extracting filename from URL: {e}")
                        pass
                
                return download_url, filename
            else:
                print(f"DEBUG: Download API Error Body: {response.text}")
        except Exception as e:
            print(f"DEBUG: Request failed in get_download_url: {e}")
            pass

        return None, None
