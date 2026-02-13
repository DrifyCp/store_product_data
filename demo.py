from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
import json
import time
import re
from datetime import datetime
import csv


def getOtherData(data, path, default=None):
    """Safely get nested value using dot notation"""
    if data is None:
        return default

    keys = path.split('.')
    value = data

    for key in keys:
        if isinstance(value, dict):
            value = value.get(key)
            if value is None:
                return default
        elif isinstance(value, list) and key.isdigit():
            try:
                value = value[int(key)]
            except (IndexError, ValueError):
                return default
        else:
            return default

    return value if value is not None else default


def transform_products_separate(products):
    """Transform products to create separate variant objects"""
    result = []

    for product in products:
        product_data = product.get("product", {}).get("product", {})
        if not product_data:
            continue

        # Common product-level details
        type_value = getOtherData(product_data, "additional_properties.type", "null")
        subtype = getOtherData(product_data, "additional_properties.subtype", "null")
        brand = (
            getOtherData(product_data, "additional_properties.brands")
            or getOtherData(product_data, "additional_properties.brand")
            or "null"
        )
        country = getOtherData(product_data, "additional_properties.country", "null")
        state = getOtherData(product_data, "additional_properties.state", "null")
        region = getOtherData(product_data, "additional_properties.region", "null")
        age = getOtherData(product_data, "additional_properties.age", "null")
        price = getOtherData(product_data, "additional_properties.price", "null")
        alcoholic_content = getOtherData(product_data, "additional_properties.content", "null")

        # Process variants
        aggregation_info = product.get("aggregation_info", [])
        if aggregation_info:
            for agg in aggregation_info:
                option = agg.get("option", {})
                variant_product = {
                    "id": product_data.get("id"),
                    "name": product_data.get("name"),
                    "description": product_data.get("description"),
                    "image": getOtherData(product_data, "images.primary.original", "null"),
                    "basic_category": product_data.get("basic_category", []),
                    "barcode": option.get("barcode", "null"),
                    "vintage": option.get("vintage", "null"),
                    "size": option.get("size", {}),
                    "price": agg.get("price", "null"),
                    "quantity": agg.get("quantity", "null"),
                    "type": type_value,
                    "subtype": subtype,
                    "brand": brand,
                    "country": country,
                    "state": state,
                    "region": region,
                    "age": age,
                    "alcoholic_content": alcoholic_content,
                }
                result.append(variant_product)
    return result


def extract_specific_fields(product):
    """Flatten and format variant product"""
    try:
        size_obj = product.get("size", {})
        size = "null"
        if size_obj:
            q = size_obj.get("quantity", "")
            m = size_obj.get("measure", "")
            size = f"{q} {m}".strip() if (q or m) else "null"

        return {
            # "handleId": product.get("id", "null"),
            "sku": product.get("barcode", "null"),
            # "name": product.get("name", "null"),
            # "description": product.get("description", "null"),
            # "vintage": product.get("vintage", "null"),
            # "category": ", ".join(product.get("basic_category", [])) or "null",
            # "variant": size,
            # "productImageUrl": product.get("image", "null"),
            # "quantity": product.get("quantity", "null"),
            "price": product.get("price", "null"),
            # "labelType": product.get("type", "null"),
            # "subtype": product.get("subtype", "null"),
            # "brand": product.get("brand", "null"),
            # "country": product.get("country", "null"),
            # "state": product.get("state", "null"),
            # "region": product.get("region", "null"),
            # "age": product.get("age", "null"),
            # "alcoholContent": product.get("alcoholic_content", "null"),
        }
    except Exception as e:
        print(f"Error extracting fields: {e}")
        return None


def save_to_csv(data, filename=None):
    """Save flattened data to CSV"""
    try:
        if not data:
            print("No data to save")
            return False

        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"cityhive_products_{timestamp}.csv"

        fieldnames = list(data[0].keys())

        with open(filename, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(data)

        print(f"✓ CSV saved: {filename} ({len(data)} records)")
        return True
    except Exception as e:
        print(f"✗ CSV error: {e}")
        return False


def save_to_json(data, filename=None):
    try:
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"cityhive_products_{timestamp}.json"

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=str)
        print(f"✓ JSON saved: {filename}")
        return True
    except Exception as e:
        print(f"✗ JSON error: {e}")
        return False


class CityHiveScraper:
    def __init__(self, headless=False):
        self.driver = None
        self.headless = headless

    def setup_driver(self):
        try:
            options = Options()
            if self.headless:
                options.add_argument('--headless')
            options.add_argument('--no-sandbox')
            options.add_argument('--disable-dev-shm-usage')
            options.add_argument('--disable-blink-features=AutomationControlled')
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option('useAutomationExtension', False)
            options.add_argument('--user-agent=Mozilla/5.0')
            self.driver = webdriver.Chrome(options=options)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            print("✓ Chrome driver ready")
            return True
        except Exception as e:
            print(f"✗ Driver setup failed: {e}")
            return False

    # def login(self, email, password):
    #     try:
    #         self.driver.get("https://merchants.cityhive.net/")
    #         time.sleep(3)
    #         email_field = WebDriverWait(self.driver, 10).until(
    #             EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='email']"))
    #         )
    #         email_field.send_keys(email)
    #         password_field = self.driver.find_element(By.CSS_SELECTOR, "input[type='password']")
    #         password_field.send_keys(password)
    #         password_field.send_keys(Keys.RETURN)
    #         time.sleep(5)
    #         if "dashboard" in self.driver.current_url:
    #             print("✓ Login success")
    #             return True
    #         else:
    #             input("Please complete login manually, then press Enter...")
    #             return True
    #     except Exception as e:
    #         print(f"✗ Login failed: {e}")
    #         return False
    def login(self, email, password):
            """Login to CityHive"""
            try:
                print("\n🔐 Logging in to CityHive...")
                
                # Go to login page
                self.driver.get("https://merchants.cityhive.net/")
                time.sleep(3)
                
                # Find and fill email
                email_field = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='email'], input[name='email']"))
                )
                email_field.clear()
                email_field.send_keys(email)
                time.sleep(1)
                
                # Find and fill password
                password_field = self.driver.find_element(By.CSS_SELECTOR, "input[type='password']")
                password_field.clear()
                password_field.send_keys(password)
                time.sleep(1)
                
                # Submit login
                password_field.send_keys(Keys.RETURN)
                time.sleep(5)
                
                # Check if login successful
                if "dashboard" in self.driver.current_url or "login" not in self.driver.current_url:
                    print("✓ Login successful")
                    return True
                else:
                    print("⚠ May need manual intervention")
                    input("Please complete login manually and press Enter...")
                    time.sleep(2)
                    return True
                    
            except Exception as e:
                print(f"✗ Login failed: {e}")
                return False
        
    def get_api_data(self, merchant_id, skip=0):
        try:
            url = f"https://api.cityhive.net/api/v1/merchants/{merchant_id}/inventory.json?grouped_by=name&limit=20&order=name+ASC&skip={skip}"
            print(f"📡 Fetching batch (skip={skip})")
            self.driver.get(url)
            time.sleep(3)
            json_match = re.search(r'({.*})', self.driver.page_source, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(1))
            return None
        except Exception as e:
            print(f"✗ Fetch failed: {e}")
            return None

    def scrape_products(self, merchant_id, total_products=100):
        all_products, skip = [], 0
        while skip < total_products:
            data = self.get_api_data(merchant_id, skip)
            if not data:
                break
            raw_products = data.get("data", {}).get("in_stock_products", [])
            if not raw_products:
                break
            transformed = transform_products_separate(raw_products)
            all_products.extend(transformed)
            if len(raw_products) < 20:
                break
            skip += 20
        return all_products

    def close(self):
        if self.driver:
            self.driver.quit()
            print("✓ Browser closed")


# def main():
#     EMAIL = "ojas@7xgrowth.com"
#     PASSWORD = "zubu$m3jLkLZb6C"
#     MERCHANT_ID = "620ad58a2fa05b6cf52f00fd"

#     scraper = CityHiveScraper(headless=False)
#     if not scraper.setup_driver():
#         return
#     if not scraper.login(EMAIL, PASSWORD):
#         return

#     products = scraper.scrape_products(MERCHANT_ID, total_products=100)
#     scraper.close()

#     if not products:
#         print("❌ No products found")
#         return

#     extracted = [extract_specific_fields(p) for p in products if p]
#     extracted = [x for x in extracted if x]

#     timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
#     save_to_csv(extracted, f"cityhive_products_{timestamp}.csv")
#     save_to_json(products, f"cityhive_products_{timestamp}.json")

#     print(f"🎉 Done! Extracted {len(extracted)} variants.")
def main():
    print("=" * 60)
    print("🏪 CityHive Product Scraper - Variant Transformation")
    print("=" * 60)
    
    # Configuration
    EMAIL = "ojas@7xgrowth.com"
    PASSWORD = "zubu$m3jLkLZb6C"
    MERCHANT_ID = "620ad58a2fa05b6cf52f00fd"
    
    # Create scraper
    scraper = CityHiveScraper(headless=False)
    
    if not scraper.setup_driver():
        return
    
    try:
        # Login
        if not scraper.login(EMAIL, PASSWORD):
            print("❌ Cannot continue without login")
            return
        
        # Get total products to scrape
        try:
            total_products = int(input("Enter total products to scrape (default 100): ") or "100")
        except:
            total_products = 100
        
        # Scrape products
        products = scraper.scrape_products(MERCHANT_ID, total_products)
        
        # Save results
        if products:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            print(f"\n💾 Saving {len(products)} variant products...")
            
            # Extract fields for CSV
            extracted_data = []
            for product in products:
                extracted = extract_specific_fields(product)
                if extracted:
                    extracted_data.append(extracted)
            
            # Save CSV
            csv_file = f"cityhive_products_{timestamp}.csv"
            if save_to_csv(extracted_data, csv_file):
                print(f"📄 CSV: {csv_file}")
            
            # Save JSON (full transformed data)
            json_file = f"cityhive_products_{timestamp}.json"
            if save_to_json(products, json_file):
                print(f"📁 JSON: {json_file}")
            
            # Show summary
            print(f"\n🎉 SUCCESS!")
            print(f"📊 Total variant products extracted: {len(products)}")
            
            # Show sample data
            if products:
                print(f"\n📋 Sample of first variant product:")
                sample = products[0]
                for key, value in sample.items():
                    if value:  # Only show non-empty values
                        print(f"   {key}: {value}")
            
        else:
            print("❌ No products were extracted")
            
    except KeyboardInterrupt:
        print("\n⏹️ Stopped by user")
    except Exception as e:
        print(f"\n💥 Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        scraper.close()
        print("\n✨ Done!")


if __name__ == "__main__":
    main()
