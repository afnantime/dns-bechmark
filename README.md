# ⚡ DNS Speed Benchmark CLI

โปรแกรมวัดความเร็ว DNS Server (DNS Benchmarking) ขนาดเล็ก ทำงานบน Command Line (CLI) พัฒนาด้วยภาษา Python 

โปรแกรมจะทำการจำลองการสืบค้นโดเมน (Domain Resolution) ที่กำหนด ไปยัง DNS Server ต่างๆ แบบ **Concurrent** เพื่อวัดเวลาตอบสนอง (Latency) พร้อมคำนวณสถิติอย่างละเอียดและแสดงผลบนตารางที่สวยงาม แยกแยะความเร็วด้วยสีสันและอันดับเหรียญทอง-เงิน-ทองแดง 🏆

---

## ✨ Features เด่น
1. **🚀 Concurrent Queries**: รันการทดสอบพร้อมกันด้วย Thread Pool ช่วยให้ทดสอบเสร็จอย่างรวดเร็ว แม้จะมี DNS Server หรือจำนวนรอบที่มาก
2. **🔥 Warm-up Round**: ทำการสืบค้นก่อนเริ่มจริง 1 รอบเพื่อไม่ให้เกิด Cold-start bias (ผลรอบแรกมักจะช้ากว่าปกติเนื่องจากการสร้าง Connection)
3. **📊 Median Metric**: มีการแสดงผลค่ามัธยฐาน (Median) ควบคู่กับค่าเฉลี่ย (Average) เพื่อให้ได้ผลลัพธ์ที่ตรงตามการใช้งานจริงมากที่สุด ไม่โดนดึงคะแนนจากกรณีอินเทอร์เน็ตกระตุกชั่วคราว (Outlier)
4. **🖥️ Windows Encoding Support**: แก้ปัญหา Unicode Encoding Error (CP874) บน Windows Console ทำให้รันแสดงผล Emoji และเส้นตารางได้ราบรื่น
5. **⚙️ Configurable**: สามารถเพิ่ม/ลด รายชื่อ DNS Server, Domain เป้าหมาย หรือตั้งค่าเริ่มต้นอื่นๆ ผ่านตัวไฟล์ `config.json` หรือผ่านคำสั่ง CLI ได้ทันที

---

## 🛠️ การติดตั้งและเตรียมระบบ

### 1. ความต้องการขั้นต่ำ
- **Python 3.7** ขึ้นไป
- **pip** (Python package installer)

### 2. ติดตั้ง Dependencies
เปิด Terminal ในโฟลเดอร์ของโปรเจกต์แล้วรันคำสั่ง:
```bash
pip install -r requirements.txt
```

---

## 🚀 การใช้งาน (Usage)

คำสั่งรันหลักของโปรแกรมแบ่งออกเป็นรูปแบบย่อยดังนี้:

### 1. รันการทดสอบความเร็ว (Benchmark)
รันคำสั่งเพื่อเริ่มทดสอบความเร็ว DNS ทั้งหมดที่อยู่ในระบบ
```bash
python dns_benchmark.py run
```
**ตัวเลือกเสริม (Arguments Override):**
คุณสามารถเพิ่มจำนวนรอบทดสอบ หรือเวลา Timeout โดยไม่ต้องแก้ไฟล์ Config ได้:
```bash
# ทดสอบ 20 รอบต่อ 1 โดเมน และตั้งค่า timeout เป็น 1.5 วินาที
python dns_benchmark.py run --rounds 20 --timeout 1.5
```

### 2. ดูการตั้งค่าปัจจุบัน
แสดงรายการ DNS Server, โดเมนที่ใช้ทดสอบ และการตั้งค่ารอบการทดสอบในปัจจุบัน:
```bash
python dns_benchmark.py list
```

### 3. จัดการ DNS Server (เพิ่ม / ลบ)
```bash
# เพิ่ม DNS Server ใหม่:
python dns_benchmark.py add-dns "Google DNS" "8.8.8.8"
python dns_benchmark.py add-dns "OpenDNS" "208.67.222.222"

# ลบ DNS Server ตาม IP:
python dns_benchmark.py remove-dns "208.67.222.222"
```

### 4. จัดการ Domain ที่ใช้ทดสอบ (เพิ่ม / ลบ)
```bash
# เพิ่ม Domain:
python dns_benchmark.py add-domain "pantip.com"
python dns_benchmark.py add-domain "github.com"

# ลบ Domain:
python dns_benchmark.py remove-domain "pantip.com"
```

### 5. ตั้งค่าค่าเริ่มต้น (Settings)
```bash
# ตั้งค่าจำนวนรอบเริ่มต้น (Default: 10 รอบ)
python dns_benchmark.py set-rounds 15

# ตั้งค่าเวลารอหมดเขตส่งข้อมูลเริ่มต้น (Default: 2.0 วินาที)
python dns_benchmark.py set-timeout 1.5
```

---

## 📂 โครงสร้างไฟล์ในระบบ

- `dns_benchmark.py` : ไฟล์โค้ดหลักของโปรแกรม
- `config.json` : ไฟล์เก็บข้อมูลคอนฟิก (สร้างให้อัตโนมัติเมื่อกดรันครั้งแรก)
- `requirements.txt` : รายชื่อ Library ภายนอกที่ต้องใช้
- `log.md` : ไฟล์บันทึกประวัติการรันคำสั่ง Command Line ของระบบ
- `README.md` : ไฟล์อธิบายการใช้งาน (ไฟล์นี้)

---

## 📝 รูปแบบไฟล์ Configuration (`config.json`)
ระบบจะทำการอ่านและเขียนข้อมูลลงใน `config.json` โดยอัตโนมัติ ซึ่งโครงสร้างข้อมูลมีรูปแบบดังนี้:
```json
{
  "dns_servers": [
    {"name": "Google DNS", "ip": "8.8.8.8"},
    {"name": "Cloudflare DNS", "ip": "1.1.1.1"}
  ],
  "domains": [
    "google.com",
    "facebook.com"
  ],
  "settings": {
    "rounds": 10,
    "timeout": 2.0
  }
}
```
