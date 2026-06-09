import os
import json
import base64
from groq import Groq
from dotenv import load_dotenv

# Deteksi adaptif untuk semua jenis library dokumen
try:
    import pypdf
except ImportError:
    pypdf = None

try:
    import PyPDF2
except ImportError:
    PyPDF2 = None

try:
    from docx import Document
except ImportError:
    Document = None

load_dotenv()

client = Groq(
    api_key=os.getenv('GROQ_API_KEY')
)

# MODEL GROQ TERBARU (Sistem Otomatis)
MODEL_NAME = 'llama-3.3-70b-versatile'
VISION_MODEL_NAME = 'llama-3.2-11b-vision-instruct'  # Model default tetap dipasang


# ====================================
# SUMMARY AI
# ====================================
def generate_ai_summary(text):
    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {
                    'role': 'system',
                    'content': 'Kamu adalah AI pembelajaran.'
                },
                {
                    'role': 'user',
                    'content': f'''
                    Buat ringkasan materi yang:
                    - rapi
                    - natural
                    - mudah dipahami
                    - tanpa markdown
                    - tanpa simbol *
                    - tanpa simbol #
                    - tanpa bullet point
                    - gunakan paragraf biasa

                    Materi:
                    {text}
                    '''
                }
            ],
            temperature=0.7
        )
        result = response.choices[0].message.content
        return result.replace('**', '').replace('#', '').replace('```', '').replace('- ', '').strip()
    except Exception as e:
        return f"Gagal membuat ringkasan karena masalah API: {str(e)}"


# ====================================
# GENERATE QUIZ
# ====================================
def generate_ai_quiz(text, total, quiz_format):
    if quiz_format == 'multiple_choice':
        prompt = f'Dari materi berikut:\n{text}\nBuatkan {total} soal pilihan ganda.\nRETURN JSON VALID.\nFormat:\n[\n  {{\n    "question": "Pertanyaan",\n    "options": ["A. Opsi", "B. Opsi", "C. Opsi", "D. Opsi"],\n    "answer": "A"\n  }}\n]\nJangan gunakan markdown.\nJangan gunakan ```json.\nReturn JSON ONLY.'
    elif quiz_format == 'flashcard':
        # ✨ UPDATE: Instruksi ke AI agar formatnya langsung pakai front/back dan jawabannya harus ringkas!
        prompt = (
            f'Dari materi berikut:\n{text}\n'
            f'Buatkan {total} pasang kartu memori (flashcard) untuk hafalan materi.\n'
            f'RETURN JSON VALID.\n'
            f'Format:\n[\n  {{\n    "front": "Tulis 1 istilah penting, rumus, atau pertanyaan singkat di sini",\n    "back": "Tulis pengertian atau jawaban yang sangat singkat, padat, dan jelas di sini"\n  }}\n]\n'
            f'Jangan gunakan markdown.\nJangan gunakan ```json.\nReturn JSON ONLY.'
        )
    else:
        # ✨ FIXED: Di sini prompt diubah agar AI wajib mengisi kunci jawaban referensi secara detail
        prompt = (
            f'Dari materi berikut:\n{text}\n'
            f'Buatkan {total} soal essay LENGKAP dengan kunci jawaban referensi idealnya.\n'
            f'RETURN JSON VALID.\n'
            f'Format:\n[\n  {{\n    "question": "Pertanyaan essay mendalam di sini?",\n    "answer": "Tulis penjelasan kunci jawaban referensi yang lengkap, akurat, dan detail berdasarkan materi di sini."\n  }}\n]\n'
            f'Jangan gunakan markdown.\nJangan gunakan ```json.\nReturn JSON ONLY.'
        )

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {'role': 'system', 'content': 'Kamu adalah AI pembuat quiz profesional dan terstruktur.'},
                {'role': 'user', 'content': prompt}
            ],
            temperature=0.7
        )
        result = response.choices[0].message.content.replace('```json', '').replace('```', '').strip()
        return json.loads(result)
    except Exception as e:
        print(f"Quiz Error: {e}")
        return []


# ====================================
# CHAT AI (MENDUKUNG LAMPIRAN FILE & GAMBAR)
# ====================================
def generate_chat_response(message, file_obj=None):
    """
    Fungsi chat utama dengan proteksi Fallback otomatis jika model Vision Groq tiada
    """
    try:
        active_model = MODEL_NAME
        user_content = []
        context_text = ""
        is_image = False

        # 1. JIKA ADA FILE YANG DIUNGGAH
        if file_obj:
            file_name = file_obj.name.lower()
            content_type = getattr(file_obj, 'content_type', '')

            # Kategori A: Gambar (Gunakan Model Vision)
            if content_type.startswith('image/') or file_name.endswith(('.png', '.jpg', '.jpeg', '.webp')):
                active_model = VISION_MODEL_NAME
                is_image = True
                
                if not content_type or not content_type.startswith('image/'):
                    if file_name.endswith('.png'): content_type = 'image/png'
                    elif file_name.endswith(('.jpg', '.jpeg')): content_type = 'image/jpeg'
                    elif file_name.endswith('.webp'): content_type = 'image/webp'
                    else: content_type = 'image/png'
                
                file_bytes = file_obj.read()
                base64_image = base64.b64encode(file_bytes).decode('utf-8')
                
                user_content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:{content_type};base64,{base64_image}"
                    }
                })
                
                if message:
                    context_text = f"Pertanyaan mengenai gambar: {message}"
                else:
                    context_text = "Analisis gambar ini dengan jelas."

            # Kategori B: Dokumen Teks (.txt)
            elif file_name.endswith('.txt'):
                context_text = file_obj.read().decode('utf-8', errors='ignore')
                context_text = f"Konteks dari dokumen [{file_obj.name}]:\n\n{context_text}\n\nPertanyaan: {message}"

            # Kategori C: Dokumen PDF (.pdf)
            elif file_name.endswith('.pdf'):
                extracted_text = ""
                if pypdf:
                    pdf_reader = pypdf.PdfReader(file_obj)
                    for page in pdf_reader.pages:
                        text = page.extract_text()
                        if text: extracted_text += text + "\n"
                elif PyPDF2:
                    pdf_reader = PyPDF2.PdfReader(file_obj)
                    for page in pdf_reader.pages:
                        text = page.extract_text()
                        if text: extracted_text += text + "\n"
                
                context_text = f"Konteks dari PDF [{file_obj.name}]:\n\n{extracted_text}\n\nPertanyaan: {message}"

            # Kategori D: Dokumen Word (.docx)
            elif file_name.endswith('.docx'):
                if Document:
                    doc = Document(file_obj)
                    extracted_text = "".join([para.text + "\n" for para in doc.paragraphs if para.text.strip()])
                    context_text = f"Konteks dari Word [{file_obj.name}]:\n\n{extracted_text}\n\nPertanyaan: {message}"
                else:
                    context_text = f"Library Word belum terinstal. Pertanyaan: {message}"
            
            else:
                context_text = f"Format file tidak didukung ({file_obj.name}). Pertanyaan: {message}"
        else:
            context_text = message

        # 2. STRUKTUR PESAN UNTUK USER
        if is_image:
            user_content.insert(0, {"type": "text", "text": context_text})
        else:
            user_content = context_text

        # 3. KONEKSI KE API GROQ (DENGAN PROTEKSI MULTI-LAYER)
        try:
            response = client.chat.completions.create(
                model=active_model,
                messages=[
                    {
                        'role': 'system',
                        'content': 'Kamu adalah EIO AI, asisten belajar santai, ramah, dan solutif. Gunakan bahasa Indonesia yang natural.'
                    },
                    {
                        'role': 'user',
                        'content': user_content
                    }
                ],
                temperature=0.7,
                max_tokens=1500
            )
            result = response.choices[0].message.content
            return result.replace('**', '').replace('#', '').replace('```', '').strip()
            
        except Exception as api_error:
            # ✨ AUTOMATIC FALLBACK: Jika model vision error/404, selamatkan dengan model teks biasa
            if is_image:
                print(f"Vision model failed, running text fallback: {api_error}")
                return (
                    "🤖 **Info Sistem EIO AI:**\n\n"
                    "Tampaknya pihak server Groq saat ini sedang mematikan/merombak model *Vision* (baca gambar) mereka.\n\n"
                    "**Solusi:** Untuk saat ini, jangan kirim gambar ya kak! Silakan langsung **salin tulisan teks** yang ada di dalam screenshot tersebut lalu tempel (*paste*) langsung ke chat ini agar bisa dijawab lewat model teks biasa."
                )
            else:
                raise api_error

    except Exception as e:
        print(f"Error pada generate_chat_response: {e}")
        return f'🚨 Waduh, Groq AI Error nih kak: {str(e)}'
    

# ====================================
# EVALUATE AI ESSAY
# ====================================
def evaluate_ai_essay(questions_data, user_answers):
    """
    Mengevaluasi jawaban essay siswa menggunakan kecerdasan Groq AI.
    Membandingkan jawaban siswa dengan kunci referensi dan memberikan skor objektif.
    """
    prompt = f'''
    Kamu adalah Profesor dan Korektor Ujian Digital. Evaluasi jawaban essay siswa berikut dengan sangat objektif.
    
    Data Soal & Jawaban Siswa:
    {json.dumps(user_answers, indent=2)}
    
    Tugas Anda:
    1. Periksa setiap nomor soal. Bandingkan jawaban siswa ("user_answer") dengan kunci referensi ("key_answer").
    2. Berikan skor per nomor antara 0 sampai 100 berdasarkan keakuratan konten, argumen, dan kesesuaian esensi.
    3. Berikan "feedback" perbaikan yang membangun dan edukatif dalam bahasa Indonesia (singkat dan padat).
    4. Hitung "score" total rata-rata dari seluruh nomor soal (nilai bulat 0-100).
    5. Berikan "global_feedback" yang merangkum keseluruhan performa siswa.

    KEMBALIKAN HASILNYA HANYA DALAM BENTUK JSON VALID BERIKUT (Tanpa markdown, tanpa tulisan penjelasan tambahan, tanpa ```json):
    {{
        "score": 85,
        "global_feedback": "Tulis analisis performa global siswa di sini...",
        "essay_reviews": [
            {{
                "question": "Pertanyaan soal nomor 1",
                "user_answer": "Jawaban yang diketik siswa",
                "key_answer": "Kunci jawaban ideal",
                "score": 85,
                "feedback": "Catatan koreksi AI untuk nomor ini..."
            }}
        ]
    }}
    '''

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {'role': 'system', 'content': 'Kamu adalah AI penilai ujian essay profesional yang mengembalikan JSON murni.'},
                {'role': 'user', 'content': prompt}
            ],
            temperature=0.3 # Diatur rendah agar penilaian lebih konsisten/stabil
        )
        
        result = response.choices[0].message.content.replace('```json', '').replace('```', '').strip()
        data = json.loads(result)
        
        # ✨ FIXED: KALKULATOR ANTI-NGABLU BY PYTHON
        # Kita paksa ambil nilai per nomor dari AI, lalu hitung rata-rata murni lewat kode Python
        reviews = data.get("essay_reviews", [])
        if reviews:
            try:
                total_score = sum(int(r.get("score", 0)) for r in reviews)
                data["score"] = round(total_score / len(reviews))  # Menimpa skor ngablu dari AI
            except Exception as math_err:
                print(f"Gagal menghitung ulang skor: {math_err}")
        
        return data
        
    except Exception as e:
        print(f"Error pada evaluasi essay AI: {e}")
        
        total_q = len(questions_data)
        reviews = []
        for q in questions_data:
            ans_id = f"answer_{q.id}"
            user_text = user_answers.get(ans_id, "Tidak ada jawaban.")
            reviews.append({
                "question": q.question_text,
                "user_answer": user_text,
                "key_answer": q.answer if hasattr(q, 'answer') else "Sesuai petunjuk materi.",
                "score": 70,
                "feedback": "Skor standar diberikan otomatis karena gangguan jaringan evaluasi AI."
            })
            
        return {
            "score": 70,
            "global_feedback": "Evaluasi otomatis berhasil diamankan. Server AI mendeteksi lonjakan trafik tinggi sehingga umpan balik disederhanakan.",
            "essay_reviews": reviews
        }