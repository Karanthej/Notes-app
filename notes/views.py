from django.shortcuts import render, redirect
from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView, CreateView, UpdateView, DeleteView
from django.urls import reverse_lazy
from .models import Note
from .forms import UserRegistrationForm, NoteForm
import markdown
from django.shortcuts import get_object_or_404
from django.contrib.auth.decorators import login_required
from django.conf import settings
from google import genai
import traceback

def register_view(request):
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password'])
            user.save()
            login(request, user)
            return redirect('note_list')
    else:
        form = UserRegistrationForm()
    return render(request, 'notes/register.html', {'form': form})

class CustomLoginView(LoginView):
    template_name = 'notes/login.html'
    redirect_authenticated_user = True

class NoteListView(LoginRequiredMixin, ListView):
    model = Note
    template_name = 'notes/note_list.html'
    context_object_name = 'notes'
    
    def get_queryset(self):
        return Note.objects.filter(user=self.request.user).order_by('-updated_at')

class NoteCreateView(LoginRequiredMixin, CreateView):
    model = Note
    form_class = NoteForm
    template_name = 'notes/note_form.html'
    success_url = reverse_lazy('note_list')

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)

class NoteUpdateView(LoginRequiredMixin, UpdateView):
    model = Note
    form_class = NoteForm
    template_name = 'notes/note_form.html'
    success_url = reverse_lazy('note_list')
    
    def get_queryset(self):
        return Note.objects.filter(user=self.request.user)

class NoteDeleteView(LoginRequiredMixin, DeleteView):
    model = Note
    template_name = 'notes/note_confirm_delete.html'
    success_url = reverse_lazy('note_list')
    
    def get_queryset(self):
        return Note.objects.filter(user=self.request.user)

@login_required
def generate_ai_insight(request, pk):
    note = get_object_or_404(Note, pk=pk, user=request.user)
    
    if not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY == 'your_gemini_api_key_here':
        note.ai_insights = "<p style='color: var(--danger);'>Error: GEMINI_API_KEY is not set in the .env file. Please add your free Gemini key.</p>"
        note.save()
        return redirect('note_update', pk=pk)

    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        prompt = f"""
        Analyze the following note. 
        If it's about a trip, provide travel recommendations, distance estimates, and budget calculations.
        If it contains mathematical problems or budgets, solve them and present them clearly.
        If it's a general note, provide a short summary or a useful tip.
        Format your response in Markdown.
        
        Note Title: {note.title}
        Note Content: {note.content}
        """
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
        )
        
        html_content = markdown.markdown(response.text)
        note.ai_insights = html_content
        note.save()
    except Exception as e:
        print(f"AI Error: {traceback.format_exc()}")
        note.ai_insights = f"<p style='color: var(--danger);'>Sorry, an error occurred: {str(e)}</p>"
        note.save()

    return redirect('note_update', pk=pk)
