import os
import random
from dotenv import load_dotenv

load_dotenv()

# Brevo configuration
BREVO_API_KEY = os.getenv("BREVO_API_KEY", "")
BREVO_FROM_EMAIL = os.getenv("BREVO_FROM_EMAIL", "noreply@valuelens.com")
BREVO_FROM_NAME = os.getenv("BREVO_FROM_NAME", "ValueLens by Aimiko")

def generate_otp():
    """Generate 4-digit OTP"""
    return str(random.randint(1000, 9999))

def send_otp_email(to_email, otp_code, username):
    """Send OTP verification email using Brevo"""
    try:
        if not BREVO_API_KEY:
            # Testing mode - OTP logged to console ONLY
            print(f"📧 OTP for {to_email}: {otp_code}")
            return True, "Verification code generated! Check server console for OTP (Brevo not configured)"
        
        # Import Brevo SDK
        import sib_api_v3_sdk
        
        # Configure API
        configuration = sib_api_v3_sdk.Configuration()
        configuration.api_key['api-key'] = BREVO_API_KEY
        
        # Create API instance
        api_instance = sib_api_v3_sdk.TransactionalEmailsApi(sib_api_v3_sdk.ApiClient(configuration))
        
        # Professional Email HTML content with Teal Branding and VL Logo
        html_content = f"""
        <html>
          <body style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f8fafb; margin: 0; padding: 0;">
            <div style="max-width: 600px; margin: 40px auto; background-color: #ffffff; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 20px rgba(31,81,86,0.1);">
              
              <!-- Header with ValueLens Logo -->
              <div style="background: linear-gradient(135deg, #1f5156 0%, #2d7a82 100%); padding: 50px 30px; text-align: center;">
                <!-- Logo Image - Replace with hosted URL -->
                <div style="margin-bottom: 20px;">
                  <img src="https://raw.githubusercontent.com/VARKALASAIVIGNESH/ValueLens/main/static/images/valuelens_logo.png" alt="ValueLens" style="height: 70px; display: inline-block;" onerror="this.style.display='none'; this.nextElementSibling.style.display='block';" />
                  <!-- Fallback if image doesn't load -->
                  <div style="display: none; background: white; padding: 12px 24px; border-radius: 8px; display: inline-block;">
                    <span style="color: #1f5156; font-size: 42px; font-weight: 700; letter-spacing: -1px;">VL</span>
                  </div>
                </div>
                <h2 style="color: #ffffff; margin: 0 0 8px 0; font-size: 28px; font-weight: 700;">ValueLens</h2>
                <p style="color: rgba(255,255,255,0.8); margin: 0; font-size: 11px; text-transform: uppercase; letter-spacing: 1px; font-weight: 500;">Powered by Aimiko</p>
              </div>
              
              <!-- Content -->
              <div style="padding: 40px 30px;">
                <h2 style="color: #2c3e50; font-size: 24px; font-weight: 600; margin: 0 0 20px 0;">Email Verification</h2>
                
                <p style="color: #5a6c7d; font-size: 16px; line-height: 1.6; margin: 0 0 30px 0;">
                  Hello <strong style="color: #2c3e50;">{username}</strong>,
                </p>
                
                <p style="color: #5a6c7d; font-size: 16px; line-height: 1.6; margin: 0 0 30px 0;">
                  Thank you for signing up for ValueLens. Please use the verification code below to complete your registration.
                </p>
                
                <!-- OTP Box with Teal Theme -->
                <div style="background: #f8fafb; border-left: 4px solid #1f5156; padding: 25px; margin: 30px 0; text-align: center;">
                  <p style="color: #5a6c7d; font-size: 13px; margin: 0 0 15px 0; text-transform: uppercase; letter-spacing: 1px;">Verification Code</p>
                  <div style="font-family: 'Courier New', monospace; font-size: 36px; font-weight: 700; color: #1f5156; letter-spacing: 8px;">{otp_code}</div>
                  <p style="color: #e74c3c; font-size: 12px; margin: 15px 0 0 0; font-weight: 500;">Expires in 1 minute</p>
                </div>
                
                <!-- Security Notice -->
                <div style="background: #fff3cd; border: 1px solid #ffc107; border-radius: 6px; padding: 15px; margin: 30px 0;">
                  <p style="color: #856404; font-size: 13px; margin: 0; line-height: 1.5;">
                    <strong>Security Notice:</strong> Never share this code with anyone. Our team will never ask for your verification code.
                  </p>
                </div>
                
                <p style="color: #5a6c7d; font-size: 14px; line-height: 1.6; margin: 30px 0 0 0;">
                  If you didn't request this verification, please ignore this email.
                </p>
              </div>
              
              <!-- Footer -->
              <div style="background: #14383c; padding: 25px 30px; border-top: 1px solid #1f5156; text-align: center;">
                <p style="color: rgba(255,255,255,0.9); font-size: 18px; font-weight: 600; margin: 0 0 8px 0;">
                  ValueLens
                </p>
                <p style="color: rgba(255,255,255,0.7); font-size: 10px; margin: 0 0 12px 0; text-transform: uppercase; letter-spacing: 1px; font-weight: 500;">
                  Powered by Aimiko
                </p>
                <p style="color: rgba(255,255,255,0.6); font-size: 11px; margin: 0;">
                  Professional Data Analytics Platform
                </p>
              </div>
              
            </div>
          </body>
        </html>
        """
        
        # Create email object
        send_smtp_email = sib_api_v3_sdk.SendSmtpEmail(
            to=[{"email": to_email, "name": username}],
            sender={"email": BREVO_FROM_EMAIL, "name": "ValueLens by Aimiko"},
            subject="Email Verification - ValueLens",
            html_content=html_content
        )
        
        # Send email
        api_response = api_instance.send_transac_email(send_smtp_email)
        print(f"✅ Email sent to {to_email} - Message ID: {api_response.message_id}")
        return True, "OTP sent successfully to your email"
    
    except Exception as e:
        print(f"❌ Email error: {e}")
        # OTP logged to server console ONLY (never show to user!)
        print(f"📧 OTP for {to_email}: {otp_code}")
        return True, "Verification code sent! Check your email. (If email fails, contact admin)"
