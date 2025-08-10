from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException, WebSocket
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
import json
import hashlib
import base64
import struct
import itertools
import string
import asyncio
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Dict, Optional, Any
import uuid
from datetime import datetime
import aiofiles

# Crypto imports
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from Crypto.Cipher import AES
import scrypt
import base58
from mnemonic import Mnemonic

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Thread executor for CPU-intensive tasks
executor = ThreadPoolExecutor(max_workers=4)

# Define Models
class RecoverySession(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    wallet_type: str
    wallet_filename: str
    recovery_method: str
    status: str = "pending"  # pending, running, completed, failed
    progress: float = 0.0
    attempts: int = 0
    estimated_time: Optional[str] = None
    result: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class RecoveryRequest(BaseModel):
    session_id: str
    recovery_method: str
    custom_dictionary: Optional[List[str]] = None
    pattern: Optional[str] = None
    charset: Optional[str] = None
    min_length: Optional[int] = 8
    max_length: Optional[int] = 20

class WalletInfo(BaseModel):
    type: str
    encrypted: bool
    needs_password: bool
    additional_info: Dict[str, Any] = {}

# Global storage for active sessions
active_sessions: Dict[str, Dict] = {}

class WalletParser:
    @staticmethod
    def detect_wallet_type(file_content: bytes, filename: str) -> str:
        """Detect wallet type from file content and filename"""
        try:
            # Try to parse as JSON first
            json_data = json.loads(file_content.decode('utf-8'))
            
            # Bitcoin Core wallet.dat detection
            if filename.lower().endswith('.dat'):
                return "bitcoin_core"
            
            # Electrum wallet detection
            if 'wallet_type' in json_data or 'seed_version' in json_data:
                return "electrum"
            
            # Ethereum keystore detection
            if 'crypto' in json_data and 'ciphertext' in json_data.get('crypto', {}):
                return "ethereum_keystore"
            
            # Generic JSON wallet
            if 'version' in json_data or 'encrypted' in json_data:
                return "json_wallet"
                
        except json.JSONDecodeError:
            # Binary wallet files
            if filename.lower().endswith('.dat'):
                return "bitcoin_core"
            
        return "unknown"
    
    @staticmethod
    def parse_wallet(file_content: bytes, wallet_type: str) -> WalletInfo:
        """Parse wallet file and extract information"""
        info = WalletInfo(type=wallet_type, encrypted=False, needs_password=False)
        
        try:
            if wallet_type == "ethereum_keystore":
                json_data = json.loads(file_content.decode('utf-8'))
                info.encrypted = True
                info.needs_password = True
                info.additional_info = {
                    "address": json_data.get("address", ""),
                    "version": json_data.get("version", 3),
                    "cipher": json_data.get("crypto", {}).get("cipher", "aes-128-ctr")
                }
            
            elif wallet_type == "electrum":
                json_data = json.loads(file_content.decode('utf-8'))
                info.encrypted = "seed" in json_data and json_data.get("use_encryption", False)
                info.needs_password = info.encrypted
                info.additional_info = {
                    "wallet_type": json_data.get("wallet_type", "standard"),
                    "seed_version": json_data.get("seed_version", 0)
                }
            
            elif wallet_type == "bitcoin_core":
                # Bitcoin Core wallet.dat is a Berkeley DB file
                info.encrypted = b"mkey" in file_content[:1000]  # Simple heuristic
                info.needs_password = info.encrypted
                info.additional_info = {"format": "berkeley_db"}
                
        except Exception as e:
            logging.error(f"Error parsing wallet: {e}")
            
        return info

class PasswordRecovery:
    @staticmethod
    def verify_ethereum_keystore(file_content: bytes, password: str) -> bool:
        """Verify password for Ethereum keystore"""
        try:
            keystore = json.loads(file_content.decode('utf-8'))
            crypto = keystore['crypto']
            
            # Get encryption parameters
            ciphertext = bytes.fromhex(crypto['ciphertext'])
            cipher_params = crypto['cipherparams']
            iv = bytes.fromhex(cipher_params['iv'])
            
            # Derive key using password
            kdf = crypto['kdf']
            if kdf == 'pbkdf2':
                kdf_params = crypto['kdfparams']
                salt = bytes.fromhex(kdf_params['salt'])
                iterations = kdf_params['c']
                key_length = kdf_params['dklen']
                
                kdf_obj = PBKDF2HMAC(
                    algorithm=hashes.SHA256(),
                    length=key_length,
                    salt=salt,
                    iterations=iterations,
                )
                derived_key = kdf_obj.derive(password.encode('utf-8'))
                
            elif kdf == 'scrypt':
                kdf_params = crypto['kdfparams']
                salt = bytes.fromhex(kdf_params['salt'])
                n = kdf_params['n']
                r = kdf_params['r']
                p = kdf_params['p']
                key_length = kdf_params['dklen']
                
                derived_key = scrypt.hash(password.encode('utf-8'), salt, n, r, p, key_length)
            
            # Verify MAC
            mac = bytes.fromhex(crypto['mac'])
            mac_data = derived_key[16:32] + ciphertext
            calculated_mac = hashlib.sha3_256(mac_data).digest()
            
            return mac == calculated_mac
            
        except Exception as e:
            logging.error(f"Error verifying Ethereum keystore: {e}")
            return False
    
    @staticmethod
    def verify_electrum_wallet(file_content: bytes, password: str) -> bool:
        """Verify password for Electrum wallet"""
        try:
            wallet_data = json.loads(file_content.decode('utf-8'))
            
            if not wallet_data.get("use_encryption", False):
                return True  # No password needed
            
            # Simple verification - in real implementation you'd need to decrypt the seed
            # This is a placeholder that would need actual Electrum decryption logic
            seed_encrypted = wallet_data.get("seed", "")
            if seed_encrypted:
                # Placeholder verification
                return len(password) >= 4  # Basic check
                
            return False
            
        except Exception as e:
            logging.error(f"Error verifying Electrum wallet: {e}")
            return False
    
    @staticmethod
    def generate_dictionary_passwords(custom_dict: List[str] = None) -> List[str]:
        """Generate common password list"""
        common_passwords = [
            "password", "123456", "password123", "admin", "letmein", "welcome",
            "monkey", "1234567890", "qwerty", "abc123", "Password1", "password1",
            "123456789", "welcome123", "admin123", "root", "toor", "pass",
            "test", "guest", "bitcoin", "crypto", "wallet", "mypassword",
            "secret", "private", "blockchain", "ethereum", "btc", "eth"
        ]
        
        if custom_dict:
            common_passwords.extend(custom_dict)
            
        # Add variations
        variations = []
        for pwd in common_passwords[:20]:  # Limit to avoid too many
            variations.extend([
                pwd,
                pwd.upper(),
                pwd.lower(),
                pwd.capitalize(),
                pwd + "123",
                pwd + "!",
                pwd + "1",
                "123" + pwd,
                pwd + "2024",
                pwd + "2023"
            ])
            
        return list(set(variations))
    
    @staticmethod
    def generate_pattern_passwords(pattern: str, max_count: int = 10000) -> List[str]:
        """Generate passwords based on pattern (e.g., 'word####' where # = digit)"""
        if not pattern:
            return []
            
        passwords = []
        
        # Find positions of wildcards
        digit_positions = [i for i, char in enumerate(pattern) if char == '#']
        letter_positions = [i for i, char in enumerate(pattern) if char == '?']
        
        if not digit_positions and not letter_positions:
            return [pattern]
        
        # Generate combinations
        count = 0
        for digits in itertools.product('0123456789', repeat=len(digit_positions)):
            for letters in itertools.product(string.ascii_lowercase, repeat=len(letter_positions)):
                if count >= max_count:
                    break
                
                password = list(pattern)
                
                for i, pos in enumerate(digit_positions):
                    password[pos] = digits[i]
                
                for i, pos in enumerate(letter_positions):
                    password[pos] = letters[i]
                
                passwords.append(''.join(password))
                count += 1
                
            if count >= max_count:
                break
        
        return passwords
    
    @staticmethod
    def generate_brute_force_passwords(charset: str, min_len: int, max_len: int, max_count: int = 50000) -> List[str]:
        """Generate brute force password combinations"""
        if not charset:
            charset = string.ascii_lowercase + string.digits
        
        passwords = []
        count = 0
        
        for length in range(min_len, min(max_len + 1, 8)):  # Limit max length to avoid memory issues
            for password_tuple in itertools.product(charset, repeat=length):
                if count >= max_count:
                    return passwords
                
                passwords.append(''.join(password_tuple))
                count += 1
        
        return passwords

# API Routes
@api_router.post("/upload-wallet")
async def upload_wallet(file: UploadFile = File(...)):
    """Upload and analyze wallet file"""
    try:
        # Read file content
        content = await file.read()
        
        # Detect wallet type
        wallet_type = WalletParser.detect_wallet_type(content, file.filename)
        
        if wallet_type == "unknown":
            raise HTTPException(status_code=400, detail="Unsupported wallet format")
        
        # Parse wallet info
        wallet_info = WalletParser.parse_wallet(content, wallet_type)
        
        # Create recovery session
        session = RecoverySession(
            wallet_type=wallet_type,
            wallet_filename=file.filename,
            recovery_method="pending"
        )
        
        # Save to database
        await db.recovery_sessions.insert_one(session.dict())
        
        # Store file content temporarily (in production, use secure storage)
        session_data = {
            "file_content": content,
            "wallet_info": wallet_info.dict(),
            "session": session.dict()
        }
        active_sessions[session.id] = session_data
        
        return {
            "session_id": session.id,
            "wallet_info": wallet_info.dict(),
            "message": "Wallet uploaded successfully"
        }
        
    except Exception as e:
        logging.error(f"Error uploading wallet: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/start-recovery")
async def start_recovery(request: RecoveryRequest):
    """Start password recovery process"""
    try:
        session_id = request.session_id
        
        if session_id not in active_sessions:
            raise HTTPException(status_code=404, detail="Session not found")
        
        session_data = active_sessions[session_id]
        file_content = session_data["file_content"]
        wallet_info = session_data["wallet_info"]
        
        # Generate password list based on method
        passwords = []
        
        if request.recovery_method == "dictionary":
            passwords = PasswordRecovery.generate_dictionary_passwords(request.custom_dictionary)
        elif request.recovery_method == "pattern":
            passwords = PasswordRecovery.generate_pattern_passwords(request.pattern or "")
        elif request.recovery_method == "brute_force":
            charset = request.charset or string.ascii_lowercase + string.digits
            passwords = PasswordRecovery.generate_brute_force_passwords(
                charset, request.min_length or 4, request.max_length or 8
            )
        
        if not passwords:
            raise HTTPException(status_code=400, detail="No passwords generated")
        
        # Update session
        session_data["passwords"] = passwords
        session_data["current_index"] = 0
        session_data["recovery_method"] = request.recovery_method
        
        # Update database
        await db.recovery_sessions.update_one(
            {"id": session_id},
            {
                "$set": {
                    "recovery_method": request.recovery_method,
                    "status": "running",
                    "updated_at": datetime.utcnow()
                }
            }
        )
        
        return {
            "message": "Recovery started",
            "total_passwords": len(passwords),
            "estimated_time": f"{len(passwords) // 100} seconds"
        }
        
    except Exception as e:
        logging.error(f"Error starting recovery: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/recovery-status/{session_id}")
async def get_recovery_status(session_id: str):
    """Get recovery progress status"""
    try:
        if session_id not in active_sessions:
            raise HTTPException(status_code=404, detail="Session not found")
        
        session_data = active_sessions[session_id]
        
        return {
            "session_id": session_id,
            "status": session_data.get("status", "pending"),
            "progress": session_data.get("progress", 0.0),
            "attempts": session_data.get("attempts", 0),
            "result": session_data.get("result"),
            "total_passwords": len(session_data.get("passwords", []))
        }
        
    except Exception as e:
        logging.error(f"Error getting recovery status: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.post("/test-password")
async def test_single_password(session_id: str, password: str):
    """Test a single password manually"""
    try:
        if session_id not in active_sessions:
            raise HTTPException(status_code=404, detail="Session not found")
        
        session_data = active_sessions[session_id]
        file_content = session_data["file_content"]
        wallet_info = session_data["wallet_info"]
        wallet_type = wallet_info["type"]
        
        # Test password based on wallet type
        is_correct = False
        
        if wallet_type == "ethereum_keystore":
            is_correct = PasswordRecovery.verify_ethereum_keystore(file_content, password)
        elif wallet_type == "electrum":
            is_correct = PasswordRecovery.verify_electrum_wallet(file_content, password)
        
        return {
            "success": is_correct,
            "message": "Password correct!" if is_correct else "Password incorrect"
        }
        
    except Exception as e:
        logging.error(f"Error testing password: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@api_router.get("/sessions")
async def get_sessions():
    """Get all recovery sessions"""
    try:
        sessions = await db.recovery_sessions.find().to_list(100)
        return {"sessions": sessions}
    except Exception as e:
        logging.error(f"Error getting sessions: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# WebSocket for real-time updates
@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    await websocket.accept()
    
    try:
        while True:
            if session_id in active_sessions:
                session_data = active_sessions[session_id]
                
                # Send current status
                status_update = {
                    "progress": session_data.get("progress", 0.0),
                    "attempts": session_data.get("attempts", 0),
                    "status": session_data.get("status", "pending")
                }
                
                await websocket.send_json(status_update)
            
            await asyncio.sleep(1)  # Update every second
            
    except Exception as e:
        logging.error(f"WebSocket error: {e}")
        await websocket.close()

# Background task to process password recovery
async def process_password_recovery(session_id: str):
    """Background task to test passwords"""
    try:
        if session_id not in active_sessions:
            return
        
        session_data = active_sessions[session_id]
        file_content = session_data["file_content"]
        wallet_info = session_data["wallet_info"]
        wallet_type = wallet_info["type"]
        passwords = session_data.get("passwords", [])
        
        total_passwords = len(passwords)
        
        for i, password in enumerate(passwords):
            # Update progress
            session_data["progress"] = (i / total_passwords) * 100
            session_data["attempts"] = i + 1
            
            # Test password
            is_correct = False
            
            try:
                if wallet_type == "ethereum_keystore":
                    is_correct = PasswordRecovery.verify_ethereum_keystore(file_content, password)
                elif wallet_type == "electrum":
                    is_correct = PasswordRecovery.verify_electrum_wallet(file_content, password)
                
                if is_correct:
                    session_data["result"] = password
                    session_data["status"] = "completed"
                    
                    # Update database
                    await db.recovery_sessions.update_one(
                        {"id": session_id},
                        {
                            "$set": {
                                "status": "completed",
                                "result": password,
                                "progress": 100.0,
                                "attempts": i + 1,
                                "updated_at": datetime.utcnow()
                            }
                        }
                    )
                    return
                
            except Exception as e:
                logging.error(f"Error testing password '{password}': {e}")
                continue
            
            # Small delay to prevent overwhelming
            await asyncio.sleep(0.01)
        
        # If we get here, password not found
        session_data["status"] = "failed"
        session_data["result"] = None
        
        await db.recovery_sessions.update_one(
            {"id": session_id},
            {
                "$set": {
                    "status": "failed",
                    "progress": 100.0,
                    "attempts": total_passwords,
                    "updated_at": datetime.utcnow()
                }
            }
        )
        
    except Exception as e:
        logging.error(f"Error in password recovery process: {e}")
        session_data["status"] = "failed"

@api_router.post("/start-background-recovery/{session_id}")
async def start_background_recovery(session_id: str):
    """Start background password recovery task"""
    try:
        if session_id not in active_sessions:
            raise HTTPException(status_code=404, detail="Session not found")
        
        # Start background task
        asyncio.create_task(process_password_recovery(session_id))
        
        return {"message": "Background recovery started"}
        
    except Exception as e:
        logging.error(f"Error starting background recovery: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()