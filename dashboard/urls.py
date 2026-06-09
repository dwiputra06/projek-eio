from django.urls import path

from .views import (
    dashboard_view,
    upload_view,
    tugas_view,
    settings_view,
    material_detail_view,
    generate_quiz_view,
    quiz_result_view,
    delete_material,
    chatbot_view,
    edit_material,
    get_chat_history,
    manage_chat_api,
    submit_essay_view,
    generate_baru_essay,
    # 🔥 TAMBAHAN: Import fungsi generate baru kuis pilihan ganda
    generate_baru_quiz
)

urlpatterns = [

    # =========================
    # DASHBOARD
    # =========================

    path(
        '',
        dashboard_view,
        name='dashboard'
    ),

    # =========================
    # UPLOAD
    # =========================

    path(
        'upload/',
        upload_view,
        name='upload'
    ),

    # =========================
    # TUGAS
    # =========================

    path(
        'tugas/',
        tugas_view,
        name='tugas'
    ),

    # =========================
    # SETTINGS
    # =========================

    path(
        'settings/',
        settings_view,
        name='settings'
    ),

    # =========================
    # DETAIL MATERI
    # =========================

    path(
        'material/<int:id>/',
        material_detail_view,
        name='material_detail'
    ),

    # =========================
    # GENERATE QUIZ & ESSAY
    # =========================

    path(
        'material/<int:id>/generate-quiz/',
        generate_quiz_view,
        name='generate_quiz'
    ),

    # ========================================
    # SUBMIT & EVALUASI ESSAY VIA AI
    # ========================================

    path(
        'material/<int:id>/essay/submit/',
        submit_essay_view,
        name='submit_essay'
    ),

    # ========================================
    # RE-GENERATE SOAL ESSAY VIA AI
    # ========================================

    path(
        'material/<int:id>/generate-baru-essay/',
        generate_baru_essay,
        name='generate_baru_essay'
    ),

    # ========================================
    # 🔥 BARU: RE-GENERATE SOAL QUIZ (PILIHAN GANDA) VIA AI
    # ========================================

    path(
        'material/<int:id>/generate-baru-quiz/',
        generate_baru_quiz,
        name='generate_baru_quiz'
    ),

    # =========================
    # QUIZ & ESSAY RESULT
    # =========================

    path(
        'quiz-result/',
        quiz_result_view,
        name='quiz_result'
    ),

    # =========================
    # EDIT MATERIAL
    # =========================

    path(
        'edit-material/<int:material_id>/',
        edit_material,
        name='edit_material'
    ),

    # =========================
    # DELETE MATERIAL
    # =========================

    path(
        'delete-material/<int:material_id>/',
        delete_material,
        name='delete_material'
    ),

    # =========================
    # CHATBOT PAGE
    # =========================

    path(
        'chatbot/',
        chatbot_view,
        name='chatbot'
    ),

    # =========================
    # CHATBOT API
    # =========================

    path(
        'api/chat-history/',
        get_chat_history,
        name='get_chat_history'
    ),
    path(
        'api/manage-chat/',
        manage_chat_api,
        name='manage_chat_api'
    ),

]