from django.db import models
from django.contrib.auth.models import User  # 🛡️ Wajib di-import untuk relasi User

# ====================================
# 1. MODEL MATERI (MATERIAL)
# ====================================
class Material(models.Model):
    # 🛡️ INI KUNCI ANTI-IDOR NYA
    user = models.ForeignKey(
        User, 
        on_delete=models.CASCADE,
        null=True,  # Supaya data materi lama di database tidak error saat dimigrasi
        blank=True
    )

    title = models.CharField(
        max_length=255
    )

    file = models.FileField(
        upload_to='materials/'
    )

    file_type = models.CharField(
        max_length=20
    )

    ai_summary = models.TextField(
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return self.title


# ====================================
# 2. MODEL CHAT SYSTEM (CHATBOT)
# ====================================
class ChatSession(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=255, default="Chat Baru")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} - {self.user.username}"


class ChatMessage(models.Model):
    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name='messages')
    sender = models.CharField(max_length=10) # 'user' atau 'ai'
    text = models.TextField()
    
    # 🌟 TAMBAHAN BARU: Kolom untuk menyimpan file chat
    file = models.FileField(upload_to='chat_uploads/', null=True, blank=True)
    
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.sender}: {self.text[:20]}"


# ====================================
# 3. MODEL EVALUASI AI (HISTORY NILAI)
# ====================================
class EssayResult(models.Model):
    """
    Menyimpan hasil jawaban, skor total, feedback global, 
    dan detail koreksi per nomor untuk halaman evaluasi.
    (Model bank soal 'EssayQuestion' dan 'Flashcard' telah dihapus, 
    soal akan ditangani murni via Session Browser untuk menghemat database).
    """
    user = models.ForeignKey(
        User, 
        on_delete=models.CASCADE
    )
    material = models.ForeignKey(
        Material, 
        on_delete=models.CASCADE
    )
    total_score = models.IntegerField(
        default=0
    )
    global_feedback = models.TextField(
        blank=True, 
        null=True
    )
    
    # Menyimpan list koreksi per nomor (jawaban user, skor nomor, review AI) dalam bentuk JSON
    detailed_corrections = models.JSONField(
        default=list
    ) 
    
    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return f"Hasil Essay {self.user.username} - {self.material.title} (Skor: {self.total_score})"