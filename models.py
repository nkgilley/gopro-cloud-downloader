from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Media(db.Model):
    id = db.Column(db.String(50), primary_key=True)
    filename = db.Column(db.String(255))
    file_extension = db.Column(db.String(10))
    type = db.Column(db.String(50))
    created_at = db.Column(db.DateTime)
    content_title = db.Column(db.String(255))
    file_size = db.Column(db.BigInteger) # Size in bytes
    thumbnail_url = db.Column(db.String(1024))
    status = db.Column(db.String(20), default='pending') # pending, downloading, downloaded, error
    local_path = db.Column(db.String(1024))
    error_message = db.Column(db.Text)

    def to_dict(self):
        return {
            'id': self.id,
            'filename': self.filename,
            'content_title': self.content_title,
            'type': self.type,
            'file_size': self.file_size,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'thumbnail_url': self.thumbnail_url,
            'status': self.status,
            'local_path': self.local_path
        }
