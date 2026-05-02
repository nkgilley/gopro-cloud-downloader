# GoPro Cloud Downloader

[![Developed with Gemini CLI](https://img.shields.io/badge/Developed%20with-Gemini%20CLI-blue?style=flat-square)](https://github.com/google-gemini/gemini-cli)

A robust Python tool with a Flask web interface to migrate your entire media library from GoPro Cloud to local storage (e.g., Unraid SMB mount).

## Features
- **Library Sync**: Fetch all media metadata, including original filenames and capture dates.
- **Dual View**: Switch between a visual **Grid View** and a data-dense **Table View**.
- **Smart Sorting**: Sort your entire library by Date, Name, Size, or Download Status.
- **Numeric Pagination**: Easily navigate large libraries (tested with 500+ items).
- **Download All**: Batch-download your entire pending library sequentially to avoid rate limits.
- **Space Validation**: Automatically checks if your target volume has enough free space before starting a bulk download.
- **Background Transfers**: Downloads happen in the background with real-time status updates in the UI.
- **In-Browser Settings**: Manage your GoPro credentials and download paths directly from the web interface.

## Setup

1. **Install Dependencies**:
   ```bash
   pip install flask requests python-dotenv flask-sqlalchemy
   ```

2. **Run the App**:
   ```bash
   python app.py
   ```
   Access the UI at `http://localhost:5001`.

3. **Configure Settings**:
   - Open the web UI and click the **Settings** button.
   - You will need two values from your browser cookies while logged into [gopro.com](https://plus.gopro.com/media-library/):
     - `gp_access_token` (Put this in **Auth Token**)
     - `gp_user_id` (Put this in **User ID**)
   - Set the **Download Directory** to your SMB mount or local folder.

## Docker Support (Recommended for Unraid)

You can run this tool as a Docker container.

1. **Build the Image**:
   ```bash
   docker build -t gopro-cloud-downloader .
   ```

2. **Run the Container**:
   ```bash
   docker run -d \
     -p 5001:5001 \
     -v /path/to/your/unraid/gopro:/app/downloads \
     -v $(pwd)/instance:/app/instance \
     --env-file .env \
     --name gopro-cloud-downloader \
     gopro-cloud-downloader
   ```

## Usage
1. **Sync**: Click **Sync Library** to fetch your latest videos and photos. This will also update original filenames (GOPRXXXX) for older files.
2. **Sort**: Use the "Sort by" dropdown or click table headers to organize your files.
3. **Migrate**: 
   - Click **Download** on individual items for surgical transfers.
   - Click **Download All** to start a safe, sequential migration of your entire pending library.
4. **Monitor**: The UI polls every 5 seconds to update the status of active downloads and disk space.

## Technical Notes
- **Rate Limiting**: The "Download All" feature downloads files one-by-one to remain within GoPro's safety limits.
- **Resiliency**: If the app is restarted, it will remember which files were already "downloaded" and skip them during a "Download All" run.
- **Naming Convention**: Files are saved as `YYYY-MM-DD_OriginalFilename.mp4` for optimal organization.

---
*This tool was developed collaboratively with **Gemini CLI**.*
