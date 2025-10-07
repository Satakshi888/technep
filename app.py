from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import re
import os
from datetime import datetime
import logging
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

# Rate limiting - 5 requests per 15 minutes per IP
limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    default_limits=["200 per day", "50 per hour"]
)

# Email configuration
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = os.getenv('SENDER_EMAIL', 'simrampal3@gmail.com')  # Your Gmail
SENDER_PASSWORD = os.getenv('SENDER_PASSWORD', 'issv cwhe msco dydv')  # Gmail App Password
# Fixed: RECIPIENT_EMAIL should be the actual email, not a string reference
RECIPIENT_EMAIL = os.getenv('RECIPIENT_EMAIL', SENDER_EMAIL)  # Where to receive emails

def validate_email(email):
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_input(data):
    """Validate form input data"""
    errors = []
    
    # Check required fields
    if not data.get('name') or len(data['name'].strip()) < 2:
        errors.append('Name must be at least 2 characters long')
    
    if not data.get('email') or not validate_email(data['email']):
        errors.append('Please provide a valid email address')
    
    if not data.get('message') or len(data['message'].strip()) < 10:
        errors.append('Message must be at least 10 characters long')
    
    # Check for potential spam/malicious content
    spam_keywords = ['viagra', 'casino', 'lottery', 'winner', 'congratulations', 'click here']
    message_lower = data.get('message', '').lower()
    if any(keyword in message_lower for keyword in spam_keywords):
        errors.append('Message contains prohibited content')
    
    return errors

def send_email(name, email, subject, message):
    """Send email using SMTP"""
    try:
        # Create message
        msg = MIMEMultipart()
        msg['From'] = SENDER_EMAIL
        msg['To'] = RECIPIENT_EMAIL
        msg['Reply-To'] = email  # User's email for easy replies
        msg['Subject'] = f"TechNep Contact: {subject}" if subject else f"TechNep Contact from {name}"
        
        # Create HTML email body for better formatting
        html_body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <h2 style="color: #cc3366;">New Contact Form Submission - TechNep</h2>
            
            <div style="background-color: #f9f9f9; padding: 20px; border-radius: 5px; margin: 20px 0;">
                <h3 style="color: #663344; margin-top: 0;">Contact Information:</h3>
                <p><strong>Name:</strong> {name}</p>
                <p><strong>Email:</strong> <a href="mailto:{email}">{email}</a></p>
                <p><strong>Subject:</strong> {subject if subject else 'No subject provided'}</p>
            </div>
            
            <div style="background-color: #fff; padding: 20px; border: 1px solid #ddd; border-radius: 5px;">
                <h3 style="color: #663344; margin-top: 0;">Message:</h3>
                <p style="white-space: pre-wrap;">{message}</p>
            </div>
            
            <div style="margin-top: 20px; padding: 10px; background-color: #f0f0f0; border-radius: 3px;">
                <small>Submitted on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</small>
            </div>
        </body>
        </html>
        """
        
        # Create plain text version as fallback
        text_body = f"""
New contact form submission from TechNep website:

Name: {name}
Email: {email}
Subject: {subject if subject else 'No subject provided'}

Message:
{message}

Submitted on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        """
        
        # Attach both HTML and plain text versions
        msg.attach(MIMEText(text_body, 'plain'))
        msg.attach(MIMEText(html_body, 'html'))
        
        # Send email
        logger.info(f"Attempting to send email via {SMTP_SERVER}:{SMTP_PORT}")
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        
        logger.info(f"Logging in with email: {SENDER_EMAIL}")
        server.login(SENDER_EMAIL, SENDER_PASSWORD)
        
        text = msg.as_string()
        server.sendmail(SENDER_EMAIL, RECIPIENT_EMAIL, text)
        server.quit()
        
        logger.info(f"Email sent successfully from {email} to {RECIPIENT_EMAIL}")
        return True
        
    except smtplib.SMTPAuthenticationError as e:
        logger.error(f"SMTP Authentication failed: {str(e)}")
        logger.error("Please check your Gmail App Password")
        return False
    except smtplib.SMTPException as e:
        logger.error(f"SMTP error occurred: {str(e)}")
        return False
    except Exception as e:
        logger.error(f"Failed to send email: {str(e)}")
        return False

@app.route('/', methods=['GET'])
def home():
    return jsonify({
        'status': 'success',
        'message': 'TechNep Contact Form API is running',
        'timestamp': datetime.now().isoformat()
    })

@app.route('/api/contact', methods=['POST'])
@limiter.limit("5 per 15 minutes")
def contact():
    try:
        # Log the incoming request
        logger.info(f"Received contact form submission from IP: {get_remote_address()}")
        
        # Get form data
        data = request.get_json() if request.is_json else request.form.to_dict()
        logger.info(f"Form data received: {list(data.keys())}")
        
        # Validate input
        errors = validate_input(data)
        if errors:
            logger.warning(f"Validation errors: {errors}")
            return jsonify({
                'status': 'error',
                'message': 'Validation failed',
                'errors': errors
            }), 400
        
        # Extract data
        name = data['name'].strip()
        email = data['email'].strip()
        subject = data.get('subject', '').strip()
        message = data['message'].strip()
        
        logger.info(f"Processing contact form for: {name} ({email})")
        
        # Send email
        if send_email(name, email, subject, message):
            return jsonify({
                'status': 'success',
                'message': 'Your message has been sent successfully! We will get back to you soon.'
            })
        else:
            return jsonify({
                'status': 'error',
                'message': 'Failed to send message. Please try again later or contact us directly.'
            }), 500
            
    except Exception as e:
        logger.error(f"Error processing contact form: {str(e)}")
        return jsonify({
            'status': 'error',
            'message': 'An unexpected error occurred. Please try again later.'
        }), 500

@app.errorhandler(429)
def ratelimit_handler(e):
    return jsonify({
        'status': 'error',
        'message': 'Too many requests. Please try again later.'
    }), 429

if __name__ == '__main__':
    # Check if environment variables are set
    print("=" * 50)
    print("TechNep Contact Form API Starting...")
    print("=" * 50)
    
    if not SENDER_EMAIL or SENDER_EMAIL == 'your-email@gmail.com':
        print("⚠️  Warning: EMAIL credentials not properly set")
        print("Please check your environment variables")
    else:
        print(f"✅ Email configuration loaded:")
        print(f"   Sender: {SENDER_EMAIL}")
        print(f"   Recipient: {RECIPIENT_EMAIL}")
        print(f"   SMTP Server: {SMTP_SERVER}:{SMTP_PORT}")
        
        # Test email configuration
        if SENDER_PASSWORD and SENDER_PASSWORD != 'your-app-password':
            print(f"   App Password: {'*' * (len(SENDER_PASSWORD) - 4) + SENDER_PASSWORD[-4:]}")
            print("✅ Gmail App Password configured")
        else:
            print("⚠️  Warning: Gmail App Password not set")
    
    print("=" * 50)
    print("Server starting on http://localhost:5000")
    print("API endpoint: http://localhost:5000/api/contact")
    print("=" * 50)
    
    app.run(debug=True, host='0.0.0.0', port=5000)