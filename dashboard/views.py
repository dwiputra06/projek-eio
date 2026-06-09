import json
import os
import time
import random
import PyPDF2
from docx import Document

from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.views.decorators.cache import never_cache
from django.contrib import messages

from .models import Material, ChatSession, ChatMessage, EssayResult
from .ai_service import generate_ai_summary, generate_ai_quiz, generate_chat_response, evaluate_ai_essay

# =========================
# GLOBAL CONFIGURATION
# =========================
MAX_AI_CONTEXT = 3000
ALLOWED_EXTENSIONS = ['PDF', 'DOCX']
MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_QUIZ_QUESTIONS = 20
MAX_CHAT_LENGTH = 500
CHAT_RATE_LIMIT = 3


# =========================
# DASHBOARD, UPLOAD, EDIT, DELETE
# =========================
@login_required
def dashboard_view(request):
    materials = Material.objects.filter(user=request.user).order_by('-id')
    return render(request, 'dashboard/index.html', {'materials': materials})

@login_required
def upload_view(request):
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        file = request.FILES.get('file')

        if not title: return render(request, 'dashboard/upload.html', {'error': 'Judul wajib diisi'})
        if not file: return render(request, 'dashboard/upload.html', {'error': 'File wajib dipilih'})

        if '.' not in file.name:
            return render(request, 'dashboard/upload.html', {'error': 'File tidak valid atau tidak memiliki ekstensi'})

        file_type = file.name.split('.')[-1].upper()
        if file_type not in ALLOWED_EXTENSIONS:
            return render(request, 'dashboard/upload.html', {'error': f'Format .{file_type.lower()} tidak didukung!'})

        if file.size > MAX_FILE_SIZE:
            return render(request, 'dashboard/upload.html', {'error': 'Ukuran terlalu besar! Maks 10 MB.'})

        material = Material.objects.create(title=title, file=file, file_type=file_type, user=request.user)
        return redirect('material_detail', id=material.id)

    return render(request, 'dashboard/upload.html')

@login_required
def edit_material(request, material_id):
    material = get_object_or_404(Material, id=material_id, user=request.user)
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        
        # Validasi Nama Modul Tidak Boleh Kosong
        if not title:
            messages.error(request, "Nama modul tidak boleh kosong!")
            return render(request, 'dashboard/edit_material.html', {'material': material})
            
        material.title = title
        
        # Update Rangkuman AI dari CKEditor
        new_summary = request.POST.get('content')
        if new_summary is not None:
            material.ai_summary = new_summary
            
        material.save()
        messages.success(request, "Perubahan materi berhasil disimpan!")
        return redirect('dashboard')
        
    return render(request, 'dashboard/edit_material.html', {'material': material})

@login_required
def delete_material(request, material_id):
    material = get_object_or_404(Material, id=material_id, user=request.user)
    try:
        if material.file and os.path.exists(material.file.path):
            os.remove(material.file.path)
    except Exception:
        pass
    material.delete()
    return redirect('dashboard')


# =========================
# EXTRACT TEXT
# =========================
def extract_text(file_path):
    extracted_text = ""
    try:
        if file_path.endswith('.pdf'):
            with open(file_path, 'rb') as pdf_file:
                reader = PyPDF2.PdfReader(pdf_file)
                for page in reader.pages:
                    if len(extracted_text) >= MAX_AI_CONTEXT: break
                    text = page.extract_text() or ""
                    text = text.replace('\n', ' ')
                    extracted_text += ' '.join(text.split()) + '\n\n'
        elif file_path.endswith('.docx'):
            doc = Document(file_path)
            for para in doc.paragraphs:
                if len(extracted_text) >= MAX_AI_CONTEXT: break
                if para.text.strip():
                    extracted_text += para.text + '\n'
    except Exception:
        return ""
    return extracted_text[:MAX_AI_CONTEXT]


# =========================
# DETAIL MATERI
# =========================
@login_required
def material_detail_view(request, id):
    material = get_object_or_404(Material, id=id, user=request.user)
    extracted_text = extract_text(material.file.path)
    session_key = f'ai_summary_{id}'

    if material.ai_summary and material.ai_summary.strip() != "":
        ai_summary = material.ai_summary
    elif session_key in request.session:
        ai_summary = request.session[session_key]
    else:
        ai_summary = generate_ai_summary(extracted_text[:MAX_AI_CONTEXT])
        request.session[session_key] = ai_summary
        material.ai_summary = ai_summary
        material.save()

    context = {
        'material': material,
        'extracted_text': extracted_text[:MAX_AI_CONTEXT],
        'ai_summary': ai_summary
    }
    return render(request, 'dashboard/detail.html', context)


# ========================================
# GENERATE QUIZ, ESSAY, FLASHCARD 
# ========================================
@login_required
def generate_quiz_view(request, id):
    material = get_object_or_404(Material, id=id, user=request.user)
    
    if material.ai_summary and material.ai_summary.strip() != "":
        ai_summary = material.ai_summary
    else:
        extracted_text = extract_text(material.file.path)
        ai_summary = generate_ai_summary(extracted_text[:MAX_AI_CONTEXT])
        material.ai_summary = ai_summary
        material.save()

    existing_quiz = request.session.get(f'quiz_{id}')
    existing_duration = request.session.get(f'duration_{id}')
    existing_format = request.session.get(f'format_{id}', 'multiple_choice')

    if request.method == 'GET':
        if existing_quiz:
            context = {
                'material': material,
                'ai_summary': ai_summary,
                'ai_quiz': existing_quiz,
                'quiz_format': existing_format,
                'duration': existing_duration or 600,
                'material_id': id  
            }
            
            if existing_format == 'flashcard':
                flashcards_data = [
                    {"front": item.get('front', item.get('question')), "back": item.get('back', item.get('answer'))}
                    for item in existing_quiz
                ]
                context['flashcards'] = flashcards_data
                context['flashcards_json'] = json.dumps(flashcards_data)
                return render(request, 'dashboard/flashcard.html', context)
                
            elif existing_format == 'essay':
                context['questions'] = existing_quiz 
                return render(request, 'dashboard/essay.html', context)
            else:
                return render(request, 'dashboard/quiz_mc.html', context)
        
        return redirect('material_detail', id=id)

    if request.method == 'POST':
        total = int(request.POST.get('total', 5))
        duration = int(request.POST.get('duration', 10))
        duration_type = request.POST.get('duration_type', 'minute')
        quiz_format = request.POST.get('format') or 'multiple_choice'

        if total > MAX_QUIZ_QUESTIONS: total = MAX_QUIZ_QUESTIONS
        duration_in_seconds = duration * 60 if duration_type == 'minute' else duration
        
        # TRIK JITU ACAK SOAL PERTAMA KALI
        variasi = random.randint(1000, 99999)
        
        if quiz_format == 'multiple_choice':
            prompt_modifier = f"\n\n[PENTING: Hasilkan soal PILIHAN GANDA yang SEPENUHNYA BARU, SEGAR, dan BERBEDA. Variasikan opsi pengecoh A, B, C, D. Kode Variasi Acak: {variasi}]"
        elif quiz_format == 'flashcard':
            prompt_modifier = f"\n\n[PENTING: Hasilkan FLASHCARD yang SEPENUHNYA BARU. Angkat poin-poin penting yang belum dibahas. Kode Variasi Acak: {variasi}]"
        else:
            prompt_modifier = f"\n\n[PENTING: Hasilkan soal ESSAY yang SEPENUHNYA BARU dan BERBEDA. Gali analisis yang lebih mendalam. Kode Variasi Acak: {variasi}]"
        
        ai_quiz = generate_ai_quiz(ai_summary + prompt_modifier, total, quiz_format)

        request.session[f'quiz_{id}'] = ai_quiz
        request.session[f'duration_{id}'] = duration_in_seconds
        request.session[f'format_{id}'] = quiz_format
        
        request.session['current_material'] = id
        request.session['current_format'] = quiz_format
        request.session.modified = True

        return redirect('generate_quiz', id=id)


# ========================================
# SUBMIT ESSAY 
# ========================================
@login_required
def submit_essay_view(request, id):
    if request.method == 'POST':
        material = get_object_or_404(Material, id=id, user=request.user)
        
        questions = request.session.get(f'quiz_{id}', [])
        
        if not questions:
            return redirect('material_detail', id=id)
            
        user_answers_payload = {}
        for index, q in enumerate(questions):
            field_name = f'answer_{index}'
            user_answer = request.POST.get(field_name, '').strip()
            
            user_answers_payload[field_name] = {
                "question": q.get('question', ''),
                "user_answer": user_answer if user_answer else "Tidak diisi",
                "key_answer": q.get('answer') or q.get('key_answer', '')
            }
            
        ai_response = evaluate_ai_essay(questions, user_answers_payload)
        
        final_score = ai_response.get('score', 0)
        global_feedback = ai_response.get('global_feedback', 'Selesai dievaluasi.')
        detailed_reviews = ai_response.get('essay_reviews', [])
        
        result_record = EssayResult.objects.create(
            user=request.user,
            material=material,
            total_score=final_score,
            global_feedback=global_feedback,
            detailed_corrections=detailed_reviews
        )
        
        request.session['last_essay_result_id'] = result_record.id
        request.session['current_material'] = id
        request.session['current_format'] = 'essay'
        return redirect('quiz_result')
        
    return redirect('dashboard')


# ========================================
# RE-GENERATE ESSAY BARU
# ========================================
@login_required
def generate_baru_essay(request, id):
    if request.method == 'POST':
        material = get_object_or_404(Material, id=id, user=request.user)
        ai_summary = material.ai_summary or ""
        total = int(request.POST.get('total', 5))
        if total > MAX_QUIZ_QUESTIONS: total = MAX_QUIZ_QUESTIONS
            
        variasi = random.randint(1000, 99999)
        prompt_modifier = f"\n\n[PENTING: Hasilkan soal essay yang SEPENUHNYA BARU dan BERBEDA dari percobaan sebelumnya. Acak konsep/teori yang ditanyakan. Kode Variasi Acak: {variasi}]"
        
        ai_quiz = generate_ai_quiz(ai_summary + prompt_modifier, total, 'essay')
        
        request.session[f'quiz_{id}'] = ai_quiz
        request.session[f'duration_{id}'] = 600
        request.session[f'format_{id}'] = 'essay'
        
        request.session['current_material'] = id
        request.session['current_format'] = 'essay'
        request.session.modified = True
        
        return redirect('generate_quiz', id=id) 
    return redirect('material_detail', id=id)


# ========================================
# RE-GENERATE QUIZ BARU (PILIHAN GANDA)
# ========================================
@login_required
def generate_baru_quiz(request, id):
    if request.method == 'POST':
        material = get_object_or_404(Material, id=id, user=request.user)
        ai_summary = material.ai_summary or ""
        total = int(request.POST.get('total', 5))
        if total > MAX_QUIZ_QUESTIONS: total = MAX_QUIZ_QUESTIONS
            
        variasi = random.randint(1000, 99999)
        prompt_modifier = f"\n\n[PENTING: Hasilkan soal Pilihan Ganda yang SEPENUHNYA BARU dan BERBEDA. Ubah opsi pengecohnya (distractor) dan acak topik materinya. Kode Variasi Acak: {variasi}]"
        
        ai_quiz = generate_ai_quiz(ai_summary + prompt_modifier, total, 'multiple_choice')
        
        request.session[f'quiz_{id}'] = ai_quiz
        request.session[f'duration_{id}'] = 600
        request.session[f'format_{id}'] = 'multiple_choice'
        
        request.session['current_material'] = id
        request.session['current_format'] = 'multiple_choice'
        request.session.modified = True
        
        return redirect('generate_quiz', id=id) 
    return redirect('material_detail', id=id)


# ========================================
# RE-GENERATE FLASHCARD BARU
# ========================================
@login_required
def generate_baru_flashcard(request, id):
    if request.method == 'POST':
        material = get_object_or_404(Material, id=id, user=request.user)
        ai_summary = material.ai_summary or ""
        total = int(request.POST.get('total', 5))
        if total > MAX_QUIZ_QUESTIONS: total = MAX_QUIZ_QUESTIONS
            
        variasi = random.randint(1000, 99999)
        prompt_modifier = f"\n\n[PENTING: Buatlah flashcard yang SEPENUHNYA BARU. Angkat fakta atau istilah lain dari materi yang belum dibahas. Kode Variasi Acak: {variasi}]"
        
        ai_quiz = generate_ai_quiz(ai_summary + prompt_modifier, total, 'flashcard')
        
        request.session[f'quiz_{id}'] = ai_quiz
        request.session[f'duration_{id}'] = 600
        request.session[f'format_{id}'] = 'flashcard'
        
        request.session['current_material'] = id
        request.session['current_format'] = 'flashcard'
        request.session.modified = True 
        
        return redirect('generate_quiz', id=id) 
    return redirect('material_detail', id=id)


# ========================================
# QUIZ & ESSAY RESULT
# ========================================
@login_required
@never_cache
def quiz_result_view(request):
    material_id = request.session.get('current_material')
    quiz_format = request.session.get('current_format', 'multiple_choice')
    context = {'material_id': material_id, 'quiz_format': quiz_format}
    
    # Pass Data Kuis JSON untuk Multiple Choice Frontend
    if material_id:
        quiz_data = request.session.get(f'quiz_{material_id}', [])
        context['quiz_data_json'] = json.dumps(quiz_data)
    else:
        context['quiz_data_json'] = "[]"
    
    if quiz_format == 'essay':
        essay_result_id = request.session.get('last_essay_result_id')
        if essay_result_id:
            result_data = get_object_or_404(EssayResult, id=essay_result_id, user=request.user)
            context['score'] = result_data.total_score
            context['feedback'] = result_data.global_feedback
            context['corrections'] = result_data.detailed_corrections
            context['essay_reviews'] = result_data.detailed_corrections
            context['material'] = result_data.material
            
    return render(request, 'dashboard/quiz_result.html', context)


# =========================
# CHATBOT PAGE, TUGAS, SETTINGS
# =========================
@login_required
def chatbot_view(request):
    return render(request, 'dashboard/chatbot.html')

@login_required
def tugas_view(request):
    return render(request, 'dashboard/tugas.html')

@login_required
def settings_view(request):
    return render(request, 'dashboard/settings.html')


# =========================
# CHATBOT API 
# =========================
@login_required
def get_chat_history(request):
    sessions = ChatSession.objects.filter(user=request.user).order_by('-created_at')
    data = [{'id': s.id, 'title': s.title} for s in sessions]
    return JsonResponse({'sessions': data})

@csrf_exempt
@login_required
def manage_chat_api(request):
    if request.method == 'POST':
        try:
            content_type = request.content_type or ''
            if 'application/json' in content_type:
                data = json.loads(request.body)
                action = data.get('action')
                session_id = data.get('id') or data.get('session_id')
                new_title = data.get('title')
                message = data.get('message', '').strip()
                uploaded_file = None
            else:
                action = request.POST.get('action')
                session_id = request.POST.get('id') or request.POST.get('session_id')
                new_title = request.POST.get('title')
                message = request.POST.get('message', '').strip()
                uploaded_file = request.FILES.get('file')

            if action == 'create':
                session = ChatSession.objects.create(user=request.user, title="Chat Baru...")
                return JsonResponse({'id': session.id, 'title': session.title})

            if action == 'rename':
                session = get_object_or_404(ChatSession, id=session_id, user=request.user)
                session.title = new_title
                session.save()
                return JsonResponse({'status': 'success', 'title': session.title})

            if action == 'delete':
                session = get_object_or_404(ChatSession, id=session_id, user=request.user)
                session.delete()
                return JsonResponse({'status': 'success'})

            if action == 'load':
                session = get_object_or_404(ChatSession, id=session_id, user=request.user)
                messages = ChatMessage.objects.filter(session=session).order_by('timestamp')
                chat_data = []
                for msg in messages:
                    msg_text = msg.text
                    if msg.file:
                        file_name = msg.file.name.split('/')[-1]
                        msg_text = f"{msg_text}\n[File: {file_name}]" if msg_text else f"[File: {file_name}]"
                    chat_data.append({'sender': msg.sender, 'text': msg_text})
                return JsonResponse({'status': 'success', 'messages': chat_data})

            if action == 'send':
                current_time = time.time()
                last_chat_time = request.session.get('last_chat_time', 0)
                if current_time - last_chat_time < CHAT_RATE_LIMIT:
                    jeda_sisa = round(CHAT_RATE_LIMIT - (current_time - last_chat_time), 1)
                    return JsonResponse({'response': f'Ngetiknya kecepatan kak! Tunggu {jeda_sisa} detik.'})

                if not message and not uploaded_file:
                    return JsonResponse({'response': 'Pesan dan file kosong'})

                if len(message) > MAX_CHAT_LENGTH:
                    return JsonResponse({'response': f'Pesan maksimal {MAX_CHAT_LENGTH} karakter.'})

                request.session['last_chat_time'] = current_time
                session = get_object_or_404(ChatSession, id=session_id, user=request.user)

                ChatMessage.objects.create(session=session, sender='user', text=message, file=uploaded_file)
                if uploaded_file: uploaded_file.seek(0)

                ai_response = generate_chat_response(message, uploaded_file)
                ChatMessage.objects.create(session=session, sender='ai', text=ai_response)
                return JsonResponse({'response': ai_response})

        except Exception as e:
            return JsonResponse({'response': f'AI Error : {str(e)}'}, status=500)

    return JsonResponse({'error': 'Invalid request'}, status=400)