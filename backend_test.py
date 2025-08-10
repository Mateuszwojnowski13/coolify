#!/usr/bin/env python3
"""
Comprehensive Backend API Testing for Wallet Password Recovery Tool
Tests all API endpoints with various scenarios
"""

import requests
import json
import time
import sys
import os
from datetime import datetime
import tempfile

class WalletRecoveryAPITester:
    def __init__(self, base_url="https://b2b9836d-5d33-4481-9e21-2c3a22974401.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.session_id = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name, success, message="", response_data=None):
        """Log test results"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name}: PASSED - {message}")
        else:
            print(f"❌ {name}: FAILED - {message}")
        
        self.test_results.append({
            "name": name,
            "success": success,
            "message": message,
            "response_data": response_data
        })

    def create_sample_ethereum_keystore(self):
        """Create a sample Ethereum keystore file for testing"""
        keystore_data = {
            "address": "d4584b5f6229b7be90727b0fc8c6b91bb895b6b8",
            "crypto": {
                "cipher": "aes-128-ctr",
                "ciphertext": "4e77046ba3f699e744acb4a89c36a3ea1158a1bd90a076d36675f4c883864377",
                "cipherparams": {
                    "iv": "a8932d0bc9c8b6b8b8c8b6b8b8c8b6b8"
                },
                "kdf": "pbkdf2",
                "kdfparams": {
                    "c": 262144,
                    "dklen": 32,
                    "prf": "hmac-sha256",
                    "salt": "b8c8b6b8b8c8b6b8b8c8b6b8b8c8b6b8b8c8b6b8b8c8b6b8b8c8b6b8b8c8b6b8"
                },
                "mac": "2103ac29920d71da29f15d75b4a16dbe95cfd7ff8faea1056c33131d846e3097"
            },
            "id": "3198bc9c-6672-5ab3-d995-4942343ae5b6",
            "version": 3
        }
        
        # Create temporary file
        temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False)
        json.dump(keystore_data, temp_file, indent=2)
        temp_file.close()
        return temp_file.name

    def test_basic_connectivity(self):
        """Test basic API connectivity"""
        try:
            response = requests.get(f"{self.base_url}/", timeout=10)
            if response.status_code == 200:
                self.log_test("Basic Connectivity", True, f"Backend accessible (Status: {response.status_code})")
                return True
            else:
                self.log_test("Basic Connectivity", False, f"Unexpected status code: {response.status_code}")
                return False
        except requests.exceptions.RequestException as e:
            self.log_test("Basic Connectivity", False, f"Connection error: {str(e)}")
            return False

    def test_wallet_upload(self):
        """Test wallet file upload endpoint"""
        try:
            # Create sample keystore file
            keystore_file = self.create_sample_ethereum_keystore()
            
            with open(keystore_file, 'rb') as f:
                files = {'file': ('test_keystore.json', f, 'application/json')}
                response = requests.post(f"{self.api_url}/upload-wallet", files=files, timeout=30)
            
            # Clean up temp file
            os.unlink(keystore_file)
            
            if response.status_code == 200:
                data = response.json()
                if 'session_id' in data and 'wallet_info' in data:
                    self.session_id = data['session_id']
                    wallet_info = data['wallet_info']
                    self.log_test("Wallet Upload", True, 
                                f"Session ID: {self.session_id}, Wallet Type: {wallet_info.get('type', 'unknown')}")
                    return True
                else:
                    self.log_test("Wallet Upload", False, "Missing session_id or wallet_info in response")
                    return False
            else:
                self.log_test("Wallet Upload", False, 
                            f"Status: {response.status_code}, Response: {response.text}")
                return False
                
        except Exception as e:
            self.log_test("Wallet Upload", False, f"Exception: {str(e)}")
            return False

    def test_recovery_methods(self):
        """Test different recovery method configurations"""
        if not self.session_id:
            self.log_test("Recovery Methods", False, "No session ID available")
            return False

        recovery_methods = [
            {
                "name": "Dictionary Attack",
                "data": {
                    "session_id": self.session_id,
                    "recovery_method": "dictionary",
                    "custom_dictionary": ["password", "123456", "test123"]
                }
            },
            {
                "name": "Pattern-Based Recovery",
                "data": {
                    "session_id": self.session_id,
                    "recovery_method": "pattern",
                    "pattern": "test####"
                }
            },
            {
                "name": "Brute Force Recovery",
                "data": {
                    "session_id": self.session_id,
                    "recovery_method": "brute_force",
                    "charset": "abc123",
                    "min_length": 3,
                    "max_length": 4
                }
            }
        ]

        all_passed = True
        for method in recovery_methods:
            try:
                response = requests.post(f"{self.api_url}/start-recovery", 
                                       json=method["data"], timeout=30)
                
                if response.status_code == 200:
                    data = response.json()
                    self.log_test(f"Recovery Method - {method['name']}", True, 
                                f"Total passwords: {data.get('total_passwords', 'unknown')}")
                else:
                    self.log_test(f"Recovery Method - {method['name']}", False, 
                                f"Status: {response.status_code}, Response: {response.text}")
                    all_passed = False
                    
            except Exception as e:
                self.log_test(f"Recovery Method - {method['name']}", False, f"Exception: {str(e)}")
                all_passed = False

        return all_passed

    def test_single_password_testing(self):
        """Test single password testing endpoint"""
        if not self.session_id:
            self.log_test("Single Password Test", False, "No session ID available")
            return False

        test_passwords = ["wrongpassword", "test123", "password"]
        
        try:
            for password in test_passwords:
                response = requests.post(
                    f"{self.api_url}/test-password",
                    params={"session_id": self.session_id, "password": password},
                    timeout=15
                )
                
                if response.status_code == 200:
                    data = response.json()
                    result = "correct" if data.get('success') else "incorrect"
                    self.log_test(f"Password Test - '{password}'", True, 
                                f"Result: {result}")
                else:
                    self.log_test(f"Password Test - '{password}'", False, 
                                f"Status: {response.status_code}")
                    return False
            
            return True
            
        except Exception as e:
            self.log_test("Single Password Test", False, f"Exception: {str(e)}")
            return False

    def test_recovery_status(self):
        """Test recovery status monitoring"""
        if not self.session_id:
            self.log_test("Recovery Status", False, "No session ID available")
            return False

        try:
            response = requests.get(f"{self.api_url}/recovery-status/{self.session_id}", timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                required_fields = ['session_id', 'status', 'progress', 'attempts']
                
                if all(field in data for field in required_fields):
                    self.log_test("Recovery Status", True, 
                                f"Status: {data['status']}, Progress: {data['progress']}%")
                    return True
                else:
                    missing = [f for f in required_fields if f not in data]
                    self.log_test("Recovery Status", False, f"Missing fields: {missing}")
                    return False
            else:
                self.log_test("Recovery Status", False, 
                            f"Status: {response.status_code}, Response: {response.text}")
                return False
                
        except Exception as e:
            self.log_test("Recovery Status", False, f"Exception: {str(e)}")
            return False

    def test_background_recovery(self):
        """Test background recovery process"""
        if not self.session_id:
            self.log_test("Background Recovery", False, "No session ID available")
            return False

        try:
            response = requests.post(f"{self.api_url}/start-background-recovery/{self.session_id}", timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                self.log_test("Background Recovery", True, data.get('message', 'Started successfully'))
                return True
            else:
                self.log_test("Background Recovery", False, 
                            f"Status: {response.status_code}, Response: {response.text}")
                return False
                
        except Exception as e:
            self.log_test("Background Recovery", False, f"Exception: {str(e)}")
            return False

    def test_sessions_endpoint(self):
        """Test sessions listing endpoint"""
        try:
            response = requests.get(f"{self.api_url}/sessions", timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                if 'sessions' in data:
                    session_count = len(data['sessions'])
                    self.log_test("Sessions Endpoint", True, f"Found {session_count} sessions")
                    return True
                else:
                    self.log_test("Sessions Endpoint", False, "Missing 'sessions' field in response")
                    return False
            else:
                self.log_test("Sessions Endpoint", False, 
                            f"Status: {response.status_code}, Response: {response.text}")
                return False
                
        except Exception as e:
            self.log_test("Sessions Endpoint", False, f"Exception: {str(e)}")
            return False

    def test_error_handling(self):
        """Test API error handling"""
        error_tests = [
            {
                "name": "Invalid Session ID",
                "url": f"{self.api_url}/recovery-status/invalid-session-id",
                "method": "GET",
                "expected_status": 404
            },
            {
                "name": "Missing File Upload",
                "url": f"{self.api_url}/upload-wallet",
                "method": "POST",
                "expected_status": 422
            }
        ]

        all_passed = True
        for test in error_tests:
            try:
                if test["method"] == "GET":
                    response = requests.get(test["url"], timeout=10)
                else:
                    response = requests.post(test["url"], timeout=10)
                
                if response.status_code == test["expected_status"]:
                    self.log_test(f"Error Handling - {test['name']}", True, 
                                f"Correctly returned {response.status_code}")
                else:
                    self.log_test(f"Error Handling - {test['name']}", False, 
                                f"Expected {test['expected_status']}, got {response.status_code}")
                    all_passed = False
                    
            except Exception as e:
                self.log_test(f"Error Handling - {test['name']}", False, f"Exception: {str(e)}")
                all_passed = False

        return all_passed

    def run_all_tests(self):
        """Run all backend API tests"""
        print("🚀 Starting Wallet Password Recovery API Tests")
        print(f"🔗 Testing API at: {self.api_url}")
        print("=" * 60)
        
        # Test sequence
        tests = [
            ("Basic Connectivity", self.test_basic_connectivity),
            ("Wallet Upload", self.test_wallet_upload),
            ("Recovery Methods", self.test_recovery_methods),
            ("Single Password Testing", self.test_single_password_testing),
            ("Recovery Status", self.test_recovery_status),
            ("Background Recovery", self.test_background_recovery),
            ("Sessions Endpoint", self.test_sessions_endpoint),
            ("Error Handling", self.test_error_handling)
        ]
        
        for test_name, test_func in tests:
            print(f"\n📋 Running {test_name} tests...")
            test_func()
            time.sleep(1)  # Brief pause between test groups
        
        # Print summary
        print("\n" + "=" * 60)
        print("📊 TEST SUMMARY")
        print("=" * 60)
        print(f"Total Tests: {self.tests_run}")
        print(f"Passed: {self.tests_passed}")
        print(f"Failed: {self.tests_run - self.tests_passed}")
        print(f"Success Rate: {(self.tests_passed/self.tests_run)*100:.1f}%")
        
        if self.session_id:
            print(f"Session ID for frontend testing: {self.session_id}")
        
        # Return success if all critical tests passed
        critical_failures = [r for r in self.test_results if not r['success'] and 
                           r['name'] in ['Basic Connectivity', 'Wallet Upload']]
        
        if critical_failures:
            print("\n❌ CRITICAL FAILURES DETECTED - Backend not ready for frontend testing")
            return False
        else:
            print("\n✅ Backend API tests completed successfully")
            return True

def main():
    """Main test execution"""
    tester = WalletRecoveryAPITester()
    success = tester.run_all_tests()
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())