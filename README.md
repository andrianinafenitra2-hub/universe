# 🎓 UniVerse — Plateforme des Grandes Universités

Plateforme numérique complète avec IA pour explorer, réagir et postuler aux meilleures universités mondiales.

## 🚀 Installation & Démarrage

### 1. Prérequis
- Python 3.10+
- Une clé API Anthropic : https://console.anthropic.com

### 2. Installer les dépendances
```bash
pip install flask flask-sqlalchemy anthropic
```

### 3. Configurer la clé API Anthropic
```bash
# Linux / Mac
export ANTHROPIC_API_KEY="sk-ant-..."

# Windows (PowerShell)
$env:ANTHROPIC_API_KEY="sk-ant-..."
```

### 4. Lancer le serveur
```bash
cd univplatform
python app.py
```

### 5. Ouvrir dans le navigateur
→ http://localhost:5000

---

## 🔐 Connexion Admin
- URL : http://localhost:5000/admin/login
- Mot de passe : `admin2024`

---

## ✨ Fonctionnalités

### Pour les visiteurs
- **Explorer** les universités avec recherche, filtres par pays et tags
- **Réagir** avec des emojis (🎓 ⭐ 🔥 💡 🏆)
- **Postuler** à une université via un formulaire
- **UniBot** — Chatbot IA pour poser des questions
- **Suggestion IA Personnalisée** — L'IA recommande les meilleures universités selon votre profil

### Pour l'admin (mot de passe: admin2024)
- **Ajouter / modifier / supprimer** des universités
- **Génération de tags par IA** depuis la description
- **Gérer les candidatures** et changer leur statut
- **Dashboard** avec statistiques

---

## 🏗️ Architecture

```
univplatform/
├── app.py                  # Application Flask principale
├── requirements.txt
├── instance/
│   └── univplatform.db    # SQLite (créé automatiquement)
├── templates/
│   ├── base.html          # Layout principal + ChatBot IA
│   ├── index.html         # Page d'accueil + grille universités
│   ├── detail.html        # Détail d'une université + réactions
│   ├── apply.html         # Formulaire de candidature
│   ├── admin_login.html
│   ├── admin_dashboard.html
│   ├── admin_university_form.html
│   └── admin_applications.html
└── static/
    ├── css/main.css       # Design "Dark Academic / Luxe Editorial"
    └── js/main.js         # Chat IA + suggestions + animations
```

## 🤖 Routes API IA

| Route | Méthode | Description |
|-------|---------|-------------|
| `/ai/chat` | POST | Chatbot général UniBot |
| `/ai/suggest` | POST | Suggestions personnalisées |
| `/ai/tags` | POST | Génération de tags depuis une description |
