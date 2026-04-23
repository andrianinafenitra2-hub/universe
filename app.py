from flask import Flask, render_template, request, jsonify, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import json, os, anthropic

app = Flask(__name__)
app.secret_key = "univplatform_secret_2024"
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///univplatform.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ─── MODELS ──────────────────────────────────────────────────────────────────

class University(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    country = db.Column(db.String(100), nullable=False)
    city = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    ranking = db.Column(db.Integer, default=0)
    image_url = db.Column(db.String(500), default='')
    website = db.Column(db.String(300), default='')
    founded = db.Column(db.Integer, default=1900)
    tags = db.Column(db.String(500), default='')  # JSON list
    programs = db.Column(db.Text, default='')     # JSON list
    tuition_min = db.Column(db.Integer, default=0)
    tuition_max = db.Column(db.Integer, default=50000)
    acceptance_rate = db.Column(db.Float, default=50.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    reactions = db.relationship('Reaction', backref='university', lazy=True)
    applications = db.relationship('Application', backref='university', lazy=True)

    def get_tags(self):
        try: return json.loads(self.tags)
        except: return []

    def get_programs(self):
        try: return json.loads(self.programs)
        except: return []

    def reaction_count(self, emoji):
        return Reaction.query.filter_by(university_id=self.id, emoji=emoji).count()

    def total_reactions(self):
        return Reaction.query.filter_by(university_id=self.id).count()

class Reaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    university_id = db.Column(db.Integer, db.ForeignKey('university.id'), nullable=False)
    session_id = db.Column(db.String(100), nullable=False)
    emoji = db.Column(db.String(10), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Application(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    university_id = db.Column(db.Integer, db.ForeignKey('university.id'), nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(200), nullable=False)
    phone = db.Column(db.String(50), default='')
    program = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, default='')
    gpa = db.Column(db.Float, default=0.0)
    status = db.Column(db.String(50), default='pending')  # pending, reviewed, accepted, rejected
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# ─── HELPERS ─────────────────────────────────────────────────────────────────

def get_session_id():
    if 'sid' not in session:
        import uuid
        session['sid'] = str(uuid.uuid4())
    return session['sid']

def is_admin():
    return session.get('admin', False)

# ─── ROUTES: PUBLIC ───────────────────────────────────────────────────────────

@app.route('/')
def index():
    query = request.args.get('q', '')
    tag = request.args.get('tag', '')
    country = request.args.get('country', '')
    sort = request.args.get('sort', 'ranking')

    unis = University.query
    if query:
        unis = unis.filter(
            University.name.ilike(f'%{query}%') |
            University.description.ilike(f'%{query}%') |
            University.tags.ilike(f'%{query}%')
        )
    if tag:
        unis = unis.filter(University.tags.ilike(f'%{tag}%'))
    if country:
        unis = unis.filter(University.country.ilike(f'%{country}%'))

    if sort == 'ranking':
        unis = unis.order_by(University.ranking.asc())
    elif sort == 'name':
        unis = unis.order_by(University.name.asc())
    elif sort == 'reactions':
        unis = unis.all()
        unis = sorted(unis, key=lambda u: u.total_reactions(), reverse=True)
        countries = db.session.query(University.country).distinct().all()
        all_tags = get_all_tags()
        return render_template('index.html', universities=unis, query=query,
                               tag=tag, country=country, sort=sort,
                               countries=[c[0] for c in countries], all_tags=all_tags)

    unis = unis.all()
    countries = db.session.query(University.country).distinct().all()
    all_tags = get_all_tags()
    return render_template('index.html', universities=unis, query=query,
                           tag=tag, country=country, sort=sort,
                           countries=[c[0] for c in countries], all_tags=all_tags)

def get_all_tags():
    all_unis = University.query.all()
    tags = set()
    for u in all_unis:
        for t in u.get_tags():
            tags.add(t)
    return sorted(list(tags))

@app.route('/university/<int:uid>')
def university_detail(uid):
    uni = University.query.get_or_404(uid)
    sid = get_session_id()
    user_reaction = Reaction.query.filter_by(university_id=uid, session_id=sid).first()
    emojis = ['🎓', '⭐', '🔥', '💡', '🏆']
    reaction_counts = {e: uni.reaction_count(e) for e in emojis}
    
    # Suggestions basées sur les tags
    tags = uni.get_tags()
    similar = []
    if tags:
        for u in University.query.all():
            if u.id != uni.id:
                u_tags = u.get_tags()
                common = len(set(tags) & set(u_tags))
                if common > 0:
                    similar.append((u, common))
        similar.sort(key=lambda x: x[1], reverse=True)
        similar = [u for u, _ in similar[:3]]

    return render_template('detail.html', uni=uni, user_reaction=user_reaction,
                           reaction_counts=reaction_counts, emojis=emojis, similar=similar)

@app.route('/apply/<int:uid>', methods=['GET', 'POST'])
def apply(uid):
    uni = University.query.get_or_404(uid)
    if request.method == 'POST':
        app_obj = Application(
            university_id=uid,
            first_name=request.form['first_name'],
            last_name=request.form['last_name'],
            email=request.form['email'],
            phone=request.form.get('phone', ''),
            program=request.form['program'],
            message=request.form.get('message', ''),
            gpa=float(request.form.get('gpa', 0) or 0)
        )
        db.session.add(app_obj)
        db.session.commit()
        flash('Candidature envoyée avec succès! 🎉', 'success')
        return redirect(url_for('university_detail', uid=uid))
    return render_template('apply.html', uni=uni)

# ─── ROUTES: REACTIONS ────────────────────────────────────────────────────────

@app.route('/react/<int:uid>', methods=['POST'])
def react(uid):
    sid = get_session_id()
    emoji = request.json.get('emoji')
    existing = Reaction.query.filter_by(university_id=uid, session_id=sid).first()
    if existing:
        if existing.emoji == emoji:
            db.session.delete(existing)
            db.session.commit()
            return jsonify({'action': 'removed', 'emoji': emoji})
        else:
            existing.emoji = emoji
            db.session.commit()
            return jsonify({'action': 'changed', 'emoji': emoji})
    else:
        r = Reaction(university_id=uid, session_id=sid, emoji=emoji)
        db.session.add(r)
        db.session.commit()
        return jsonify({'action': 'added', 'emoji': emoji})

@app.route('/reactions/<int:uid>')
def get_reactions(uid):
    uni = University.query.get_or_404(uid)
    emojis = ['🎓', '⭐', '🔥', '💡', '🏆']
    return jsonify({e: uni.reaction_count(e) for e in emojis})

# ─── ROUTES: AI ───────────────────────────────────────────────────────────────

@app.route('/ai/suggest', methods=['POST'])
def ai_suggest():
    data = request.json
    interests = data.get('interests', '')
    budget = data.get('budget', '')
    level = data.get('level', '')
    
    unis = University.query.all()
    unis_list = [{'name': u.name, 'country': u.country, 'tags': u.get_tags(),
                  'ranking': u.ranking, 'programs': u.get_programs(),
                  'tuition_min': u.tuition_min, 'tuition_max': u.tuition_max,
                  'acceptance_rate': u.acceptance_rate} for u in unis]

    prompt = f"""Tu es un conseiller expert en orientation universitaire internationale.
Voici les universités disponibles sur notre plateforme: {json.dumps(unis_list, ensure_ascii=False)}

Un étudiant cherche des suggestions avec ce profil:
- Intérêts/domaine d'études: {interests}
- Budget annuel (en USD): {budget}
- Niveau d'études: {level}

Suggère les 3 meilleures universités de la liste pour ce profil.
Réponds UNIQUEMENT en JSON valide avec ce format exact:
{{
  "suggestions": [
    {{
      "name": "nom exact de l'université",
      "reason": "raison courte en français (2-3 phrases)",
      "match_score": 85,
      "highlight": "point fort principal"
    }}
  ],
  "advice": "conseil personnalisé court en français"
}}"""

    try:
        client = anthropic.Anthropic()
        msg = client.messages.create(
            model="claude-opus-4-5",
            max_tokens=1000,
            messages=[{"role": "user", "content": prompt}]
        )
        text = msg.content[0].text.strip()
        # clean markdown fences
        if text.startswith('```'):
            text = text.split('\n', 1)[1].rsplit('```', 1)[0]
        result = json.loads(text)
        # attach IDs
        for s in result.get('suggestions', []):
            u = University.query.filter_by(name=s['name']).first()
            s['id'] = u.id if u else None
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/ai/tags', methods=['POST'])
def ai_tags():
    """Generate tags for a university description"""
    data = request.json
    text = data.get('text', '')
    if not text:
        return jsonify({'tags': []})
    try:
        client = anthropic.Anthropic()
        msg = client.messages.create(
            model="claude-opus-4-5",
            max_tokens=200,
            messages=[{"role": "user", "content": f"""Génère 5-8 tags pertinents en anglais pour cette université.
Description: {text}
Réponds UNIQUEMENT avec un tableau JSON de strings. Ex: ["research","engineering","ivy-league"]"""}]
        )
        text_r = msg.content[0].text.strip()
        if text_r.startswith('```'):
            text_r = text_r.split('\n', 1)[1].rsplit('```', 1)[0]
        tags = json.loads(text_r)
        return jsonify({'tags': tags})
    except Exception as e:
        return jsonify({'tags': [], 'error': str(e)})

@app.route('/ai/chat', methods=['POST'])
def ai_chat():
    """General AI chatbot about universities"""
    data = request.json
    message = data.get('message', '')
    history = data.get('history', [])
    
    unis = University.query.all()
    unis_context = [{'name': u.name, 'country': u.country, 'ranking': u.ranking,
                     'tags': u.get_tags()} for u in unis]
    
    system = f"""Tu es UniBot, un assistant IA spécialisé dans les grandes universités mondiales.
Tu aides les étudiants à choisir leur université idéale.
Universités disponibles sur la plateforme: {json.dumps(unis_context, ensure_ascii=False)}
Réponds toujours en français, de façon chaleureuse et précise."""

    messages = history + [{"role": "user", "content": message}]
    
    try:
        client = anthropic.Anthropic()
        msg = client.messages.create(
            model="claude-opus-4-5",
            max_tokens=500,
            system=system,
            messages=messages
        )
        return jsonify({'response': msg.content[0].text})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ─── ROUTES: ADMIN ────────────────────────────────────────────────────────────

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        if request.form['password'] == 'admin2024':
            session['admin'] = True
            return redirect(url_for('admin_dashboard'))
        flash('Mot de passe incorrect', 'error')
    return render_template('admin_login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin', None)
    return redirect(url_for('index'))

@app.route('/admin')
def admin_dashboard():
    if not is_admin():
        return redirect(url_for('admin_login'))
    unis = University.query.order_by(University.ranking).all()
    apps = Application.query.order_by(Application.created_at.desc()).limit(10).all()
    total_apps = Application.query.count()
    total_reactions = Reaction.query.count()
    return render_template('admin_dashboard.html', universities=unis,
                           recent_apps=apps, total_apps=total_apps,
                           total_reactions=total_reactions)

@app.route('/admin/university/new', methods=['GET', 'POST'])
def admin_new_university():
    if not is_admin():
        return redirect(url_for('admin_login'))
    if request.method == 'POST':
        tags_raw = request.form.get('tags', '')
        programs_raw = request.form.get('programs', '')
        tags_list = [t.strip() for t in tags_raw.split(',') if t.strip()]
        programs_list = [p.strip() for p in programs_raw.split('\n') if p.strip()]
        
        uni = University(
            name=request.form['name'],
            country=request.form['country'],
            city=request.form['city'],
            description=request.form['description'],
            ranking=int(request.form.get('ranking', 999)),
            image_url=request.form.get('image_url', ''),
            website=request.form.get('website', ''),
            founded=int(request.form.get('founded', 1900)),
            tags=json.dumps(tags_list),
            programs=json.dumps(programs_list),
            tuition_min=int(request.form.get('tuition_min', 0)),
            tuition_max=int(request.form.get('tuition_max', 50000)),
            acceptance_rate=float(request.form.get('acceptance_rate', 50.0))
        )
        db.session.add(uni)
        db.session.commit()
        flash(f'Université "{uni.name}" ajoutée avec succès!', 'success')
        return redirect(url_for('admin_dashboard'))
    return render_template('admin_university_form.html', uni=None)

@app.route('/admin/university/<int:uid>/edit', methods=['GET', 'POST'])
def admin_edit_university(uid):
    if not is_admin():
        return redirect(url_for('admin_login'))
    uni = University.query.get_or_404(uid)
    if request.method == 'POST':
        tags_raw = request.form.get('tags', '')
        programs_raw = request.form.get('programs', '')
        uni.name = request.form['name']
        uni.country = request.form['country']
        uni.city = request.form['city']
        uni.description = request.form['description']
        uni.ranking = int(request.form.get('ranking', 999))
        uni.image_url = request.form.get('image_url', '')
        uni.website = request.form.get('website', '')
        uni.founded = int(request.form.get('founded', 1900))
        uni.tags = json.dumps([t.strip() for t in tags_raw.split(',') if t.strip()])
        uni.programs = json.dumps([p.strip() for p in programs_raw.split('\n') if p.strip()])
        uni.tuition_min = int(request.form.get('tuition_min', 0))
        uni.tuition_max = int(request.form.get('tuition_max', 50000))
        uni.acceptance_rate = float(request.form.get('acceptance_rate', 50.0))
        db.session.commit()
        flash('Université mise à jour!', 'success')
        return redirect(url_for('admin_dashboard'))
    return render_template('admin_university_form.html', uni=uni)

@app.route('/admin/university/<int:uid>/delete', methods=['POST'])
def admin_delete_university(uid):
    if not is_admin():
        return redirect(url_for('admin_login'))
    uni = University.query.get_or_404(uid)
    db.session.delete(uni)
    db.session.commit()
    flash('Université supprimée.', 'info')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/applications')
def admin_applications():
    if not is_admin():
        return redirect(url_for('admin_login'))
    apps = Application.query.order_by(Application.created_at.desc()).all()
    return render_template('admin_applications.html', applications=apps)

@app.route('/admin/application/<int:aid>/status', methods=['POST'])
def update_app_status(aid):
    if not is_admin():
        return jsonify({'error': 'unauthorized'}), 401
    app_obj = Application.query.get_or_404(aid)
    app_obj.status = request.json.get('status', 'pending')
    db.session.commit()
    return jsonify({'status': app_obj.status})

# ─── SEED DATA ────────────────────────────────────────────────────────────────

def seed_data():
    if University.query.count() > 0:
        return
    universities = [
        {
            "name": "Massachusetts Institute of Technology",
            "country": "États-Unis", "city": "Cambridge",
            "description": "Le MIT est l'une des universités les plus prestigieuses au monde, reconnue pour son excellence en sciences, technologie, ingénierie et mathématiques. Fondée en 1861, elle a produit 97 lauréats du prix Nobel.",
            "ranking": 1, "founded": 1861,
            "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/0/0c/MIT_logo.svg/400px-MIT_logo.svg.png",
            "website": "https://www.mit.edu",
            "tags": json.dumps(["STEM", "research", "technology", "innovation", "engineering", "top-ranked"]),
            "programs": json.dumps(["Computer Science", "Electrical Engineering", "Physics", "Mathematics", "Aerospace Engineering", "Business"]),
            "tuition_min": 55000, "tuition_max": 75000, "acceptance_rate": 4.7
        },
        {
            "name": "Harvard University",
            "country": "États-Unis", "city": "Cambridge",
            "description": "Fondée en 1636, Harvard est la plus ancienne université des États-Unis. Elle est mondialement reconnue pour ses facultés de droit, médecine, business et sciences humaines. Son endowment de 50 milliards de dollars en fait l'université la plus riche du monde.",
            "ranking": 2, "founded": 1636,
            "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/7/70/Harvard_University_logo.svg/400px-Harvard_University_logo.svg.png",
            "website": "https://www.harvard.edu",
            "tags": json.dumps(["ivy-league", "law", "medicine", "business", "humanities", "research", "top-ranked"]),
            "programs": json.dumps(["Law", "Medicine", "Business (MBA)", "Economics", "Political Science", "Computer Science"]),
            "tuition_min": 54000, "tuition_max": 74000, "acceptance_rate": 3.4
        },
        {
            "name": "Université de Paris (Sorbonne)",
            "country": "France", "city": "Paris",
            "description": "La Sorbonne est l'une des universités les plus anciennes d'Europe, fondée au XIIIe siècle. Elle est reconnue pour ses programmes en lettres, sciences humaines, droit et sciences. Un haut lieu du savoir et de la culture française.",
            "ranking": 83, "founded": 1257,
            "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/2/21/Logo_Sorbonne_Universit%C3%A9.svg/400px-Logo_Sorbonne_Universit%C3%A9.svg.png",
            "website": "https://www.sorbonne-universite.fr",
            "tags": json.dumps(["humanities", "arts", "law", "science", "history", "europe", "french"]),
            "programs": json.dumps(["Lettres & Langues", "Sciences", "Médecine", "Droit", "Histoire", "Philosophie"]),
            "tuition_min": 200, "tuition_max": 4000, "acceptance_rate": 25.0
        },
        {
            "name": "University of Oxford",
            "country": "Royaume-Uni", "city": "Oxford",
            "description": "L'Université d'Oxford est la plus ancienne université du monde anglophone, fondée au XIe siècle. Connue pour son système tutorial unique, elle a formé 28 premiers ministres britanniques et des dizaines de chefs d'état à travers le monde.",
            "ranking": 4, "founded": 1096,
            "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/f/ff/Oxford-University-Circlet.svg/400px-Oxford-University-Circlet.svg.png",
            "website": "https://www.ox.ac.uk",
            "tags": json.dumps(["humanities", "research", "politics", "law", "science", "historic", "top-ranked"]),
            "programs": json.dumps(["PPE", "Medicine", "Law", "Computer Science", "Mathematics", "History"]),
            "tuition_min": 30000, "tuition_max": 45000, "acceptance_rate": 17.5
        },
        {
            "name": "ETH Zürich",
            "country": "Suisse", "city": "Zürich",
            "description": "L'ETH Zürich est considérée comme la meilleure université technique d'Europe continentale. Comptant 21 prix Nobel parmi ses anciens élèves et professeurs, dont Albert Einstein, elle excelle en ingénierie, sciences naturelles et informatique.",
            "ranking": 7, "founded": 1855,
            "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/9/99/ETH_Z%C3%BCrich_Logo_black.svg/400px-ETH_Z%C3%BCrich_Logo_black.svg.png",
            "website": "https://ethz.ch",
            "tags": json.dumps(["engineering", "technology", "science", "research", "europe", "innovation"]),
            "programs": json.dumps(["Computer Science", "Electrical Engineering", "Civil Engineering", "Physics", "Mathematics", "Architecture"]),
            "tuition_min": 730, "tuition_max": 1460, "acceptance_rate": 27.0
        },
        {
            "name": "National University of Singapore",
            "country": "Singapour", "city": "Singapour",
            "description": "La NUS est la meilleure université d'Asie selon de nombreux classements. Elle offre une combinaison unique de rigueur académique occidentale et de perspectives asiatiques, avec des programmes leaders en business, ingénierie et sciences.",
            "ranking": 8, "founded": 1905,
            "image_url": "https://upload.wikimedia.org/wikipedia/en/thumb/b/b9/NUS_coat_of_arms.svg/400px-NUS_coat_of_arms.svg.png",
            "website": "https://www.nus.edu.sg",
            "tags": json.dumps(["asia", "business", "engineering", "research", "multicultural", "top-ranked"]),
            "programs": json.dumps(["Business Administration", "Computer Science", "Engineering", "Medicine", "Law", "Arts & Social Sciences"]),
            "tuition_min": 13000, "tuition_max": 28000, "acceptance_rate": 15.0
        },
        {
            "name": "Université de Montréal",
            "country": "Canada", "city": "Montréal",
            "description": "L'Université de Montréal est la plus grande université francophone en dehors de France. Reconnue pour ses recherches en IA (Mila - Institut d'IA de Montréal), médecine et sciences humaines. Idéale pour les francophones souhaitant étudier en Amérique du Nord.",
            "ranking": 111, "founded": 1878,
            "image_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/b/b8/Universit%C3%A9_de_Montr%C3%A9al_logo.svg/400px-Universit%C3%A9_de_Montr%C3%A9al_logo.svg.png",
            "website": "https://www.umontreal.ca",
            "tags": json.dumps(["french", "AI", "medicine", "research", "canada", "affordable"]),
            "programs": json.dumps(["Intelligence Artificielle", "Médecine", "Droit", "Sciences", "Lettres", "Administration"]),
            "tuition_min": 8000, "tuition_max": 20000, "acceptance_rate": 40.0
        },
        {
            "name": "University of Tokyo",
            "country": "Japon", "city": "Tokyo",
            "description": "Fondée en 1877, l'Université de Tokyo (Todai) est la plus prestigieuse université du Japon. Elle est connue pour ses recherches de pointe en sciences, ingénierie et médecine. Elle forme l'élite japonaise depuis plus d'un siècle.",
            "ranking": 28, "founded": 1877,
            "image_url": "https://upload.wikimedia.org/wikipedia/en/thumb/4/44/Univ_of_tokyo_logo.svg/400px-Univ_of_tokyo_logo.svg.png",
            "website": "https://www.u-tokyo.ac.jp",
            "tags": json.dumps(["asia", "engineering", "science", "research", "japan", "prestigious"]),
            "programs": json.dumps(["Engineering", "Medicine", "Science", "Law", "Economics", "Arts"]),
            "tuition_min": 5000, "tuition_max": 8000, "acceptance_rate": 30.0
        }
    ]
    for data in universities:
        uni = University(**data)
        db.session.add(uni)
    db.session.commit()
    print("✅ Données de départ insérées.")

# ─── MAIN ─────────────────────────────────────────────────────────────────────

with app.app_context():
    db.create_all()
    seed_data()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
