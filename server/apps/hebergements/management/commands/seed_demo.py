import os

from django.core.management.base import BaseCommand

from apps.hebergements.models import HebergementModel
from apps.users import api as users
from config.demo import refuser_en_production

U = "https://images.unsplash.com/"
Q = "?q=80&w=1200&auto=format&fit=crop"

INTERIORS = [
    f"{U}photo-1618221195710-dd6b41faaea6{Q}",
    f"{U}photo-1582719478250-c89cae4dc85b{Q}",
    f"{U}photo-1584622650111-993a426fbf0a{Q}",
    f"{U}photo-1512918728675-ed5a9ecdebfd{Q}",
]

DEMO = [
    ("Villa Hibiscus", "villa", "Assinie", "Bord de lagune, Assinie-Mafia", 125000, 4.8, 64, 8,
     "photo-1613490493576-7fde63acd811", ["piscine", "wifi", "clim", "parking", "jardin"],
     "Villa pieds dans l'eau entre lagune et océan. Quatre chambres climatisées, grande terrasse en bois et piscine privée. Idéale pour les familles et les groupes d'amis qui veulent profiter de la plage d'Assinie au calme."),
    ("Riad Jasmin", "chambre_hotel", "Marrakech", "Médina, Derb Sidi Bouloukat", 85000, 4.9, 212, 4,
     "photo-1539020140153-e479b8c22e70", ["wifi", "clim", "spa"],
     "Riad traditionnel au cœur de la médina, à cinq minutes à pied de la place Jemaa el-Fna. Patio fleuri, hammam et petit-déjeuner marocain servi sur le toit-terrasse."),
    ("Loft Plateau", "appartement", "Dakar", "Plateau, rue Carnot", 60000, 4.7, 98, 3,
     "photo-1502672260266-1c1e55240c5f", ["wifi", "clim", "cuisine"],
     "Loft lumineux en plein centre de Dakar, proche des restaurants et du marché Kermel. Cuisine équipée, espace de travail et connexion fibre."),
    ("Suite Océan", "chambre_hotel", "Dakar", "Les Almadies", 90000, 4.8, 143, 2,
     "photo-1499793983690-e29da59ef1c2", ["piscine", "wifi", "clim", "spa", "gym"],
     "Suite avec vue sur l'Atlantique à la pointe des Almadies. Accès à la piscine à débordement, au spa et à la salle de sport de l'hôtel."),
    ("Résidence Lagune", "appartement", "Lomé", "Bè Kpota, près de la lagune", 35000, 4.6, 51, 4,
     "photo-1522708323590-d24dbb6b0267", ["wifi", "clim", "cuisine", "parking"],
     "Appartement deux chambres entièrement meublé, dans un quartier calme de Lomé. À dix minutes de la plage et du grand marché."),
    ("Hôtel Sarakawa View", "chambre_hotel", "Lomé", "Boulevard du Mono", 55000, 4.5, 187, 2,
     "photo-1566073771259-6a8506099945", ["piscine", "wifi", "clim", "parking", "gym"],
     "Chambre supérieure face à la mer sur le boulevard du Mono. Piscine, restaurant et navette vers l'aéroport."),
    ("Villa Cocody", "villa", "Abidjan", "Cocody, Riviera 3", 110000, 4.7, 76, 6,
     "photo-1600596542815-ffad4c1539a9", ["piscine", "wifi", "clim", "parking", "jardin", "cuisine"],
     "Villa moderne avec jardin tropical dans le quartier résidentiel de Cocody. Personnel de maison disponible sur demande."),
    ("Studio Plateau Business", "studio", "Abidjan", "Plateau, avenue Chardy", 40000, 4.4, 39, 2,
     "photo-1560448204-e02f11c3d0e2", ["wifi", "clim", "cuisine"],
     "Studio fonctionnel au cœur du quartier d'affaires, parfait pour un déplacement professionnel."),
    ("Auberge Ganvié", "auberge", "Cotonou", "Fidjrossè plage", 25000, 4.5, 58, 3,
     "photo-1520250497591-112f2f40a3f4", ["wifi", "jardin"],
     "Auberge conviviale à deux pas de la plage de Fidjrossè. Excursions organisées vers la cité lacustre de Ganvié."),
    ("Maison de Pierre", "maison_entiere", "Kigali", "Kiyovu", 55000, 4.9, 121, 5,
     "photo-1568605114967-8130f3a36994", ["wifi", "parking", "jardin", "cuisine"],
     "Maison en pierre volcanique avec vue sur les collines de Kigali. Calme absolu, cheminée et grand jardin."),
    ("Bungalow Lagon", "villa", "Zanzibar", "Paje, côte est", 180000, 4.9, 167, 4,
     "photo-1590523277543-a94d2e4eb00b", ["piscine", "wifi", "clim", "spa"],
     "Bungalow sur pilotis face au lagon turquoise de Paje. Petit-déjeuner inclus et accès direct à la plage."),
    ("Accra Skyline Apartment", "appartement", "Accra", "Airport Residential Area", 70000, 4.6, 88, 4,
     "photo-1545324418-cc1a3fa10c00", ["piscine", "wifi", "clim", "gym", "parking"],
     "Appartement haut de gamme au 12e étage, vue panoramique sur Accra. Piscine sur le toit et sécurité 24h/24."),
    # Establishments of the Togolese coast, from Baguida to Aného (Kwa-Ba Evasion: seed_evasion_demo adds their board)
    ("Résidence Baguida Plage", "residence", "Baguida", "Route d'Aného, Baguida", 60000, 4.6, 42, 4,
     "photo-1566073771259-6a8506099945", ["piscine", "wifi", "clim", "parking", "acces_plage"],
     "Résidence hôtelière les pieds dans le sable, à vingt minutes de l'aéroport. Appartements climatisés, piscine face à la mer et demi-pension servie au restaurant de plage."),
    ("Avépozo Beach Lodge", "chambre_hotel", "Avépozo", "Bord de mer, Avépozo", 45000, 4.5, 27, 2,
     "photo-1499793983690-e29da59ef1c2", ["wifi", "clim", "jardin", "acces_plage"],
     "Lodge de bungalows dans un jardin de cocotiers, au bord de la plage d'Avépozo. Pension complète avec poisson grillé du jour et feu de camp le soir."),
    ("Lac Togo Resort", "chambre_hotel", "Agbodrafo", "Rive du lac Togo, Agbodrafo", 95000, 4.8, 64, 3,
     "photo-1590523277543-a94d2e4eb00b", ["piscine", "wifi", "clim", "parking", "spa"],
     "Resort tout compris sur la rive du lac Togo : kayak, paddle et pédalo, mini-club pour les enfants et cocktails au coucher du soleil. Traversée en pirogue vers Togoville sur demande."),
    ("Aného Bay Resort", "residence", "Aného", "Front de mer, Aného", 120000, 4.9, 38, 6,
     "photo-1613490493576-7fde63acd811", ["piscine", "wifi", "clim", "parking", "acces_plage"],
     "Résidence tout compris face à l'océan, entre mer et lagune. Navette depuis l'aéroport, soirées DJ et barbecue de plage, bracelet tout compris pour toute la famille."),
    # Other establishments of the coast, whose Evasion offer shows every state of the back-office and of the agent
    # (declared, not compliant, to review, taken out, draft: seed_evasion_demo)
    ("Hôtel Baguida Lagune", "chambre_hotel", "Baguida", "Bord de lagune, Baguida", 40000, 4.4, 18, 2,
     "photo-1568605114967-8130f3a36994", ["wifi", "clim", "parking", "acces_plage"],
     "Petit hôtel entre lagune et océan, à dix minutes de Lomé. Chambres climatisées, petit-déjeuner en terrasse et plage à deux pas."),
    ("Auberge des Cocotiers", "auberge", "Avépozo", "Plage d'Avépozo", 22000, 4.3, 31, 3,
     "photo-1520250497591-112f2f40a3f4", ["wifi", "jardin", "acces_plage"],
     "Auberge familiale sous les cocotiers, au bord de la plage d'Avépozo. Petit-déjeuner local et hamacs face à la mer."),
    ("Résidence Glidji", "residence", "Glidji", "Route de Glidji, Aného", 50000, 4.5, 22, 4,
     "photo-1560448204-e02f11c3d0e2", ["piscine", "wifi", "clim", "parking"],
     "Résidence au calme à l'entrée d'Aného, à cinq minutes de la plage. Appartements équipés, piscine et petit-déjeuner servi au jardin."),
    ("Villa Rive du Lac", "villa", "Agbodrafo", "Rive du lac Togo, Agbodrafo", 85000, 4.6, 14, 6,
     "photo-1600596542815-ffad4c1539a9", ["piscine", "wifi", "clim", "parking", "jardin"],
     "Villa avec piscine sur la rive du lac Togo, ponton privé et kayaks. Idéale en famille ou entre amis."),
    ("Hôtel Petit-Popo", "chambre_hotel", "Aného", "Quartier historique, Aného", 38000, 4.4, 26, 2,
     "photo-1545324418-cc1a3fa10c00", ["wifi", "clim", "acces_plage"],
     "Hôtel de caractère dans le vieux quartier d'Aného, l'ancienne Petit-Popo. Chambres sur la mer et petit-déjeuner inclus."),
]


# Exact position of each demo listing (latitude, longitude)
POSITIONS = {
    "Villa Hibiscus": (5.1278, -3.2867),
    "Riad Jasmin": (31.6295, -7.9811),
    "Loft Plateau": (14.6697, -17.4351),
    "Suite Océan": (14.744, -17.5126),
    "Résidence Lagune": (6.159, 1.252),
    "Hôtel Sarakawa View": (6.1247, 1.2514),
    "Villa Cocody": (5.366, -3.955),
    "Studio Plateau Business": (5.326, -4.019),
    "Auberge Ganvié": (6.354, 2.361),
    "Maison de Pierre": (-1.948, 30.062),
    "Bungalow Lagon": (-6.265, 39.537),
    "Accra Skyline Apartment": (5.602, -0.18),
    "Résidence Baguida Plage": (6.1609, 1.3231),
    "Avépozo Beach Lodge": (6.1681, 1.3542),
    "Lac Togo Resort": (6.2242, 1.4790),
    "Aného Bay Resort": (6.2283, 1.5925),
    "Hôtel Baguida Lagune": (6.1652, 1.3189),
    "Auberge des Cocotiers": (6.1669, 1.3601),
    "Résidence Glidji": (6.2408, 1.5733),
    "Villa Rive du Lac": (6.2267, 1.4712),
    "Hôtel Petit-Popo": (6.2297, 1.5961),
}

# Typical details per listing type (bedrooms, bathrooms, beds, breakfast)
DETAILS = {
    'villa': {'chambres': 4, 'salles_de_bain': 3, 'lits_doubles': 3, 'lits_simples': 2,
              'petit_dejeuner': 'option', 'petit_dejeuner_prix': 5000},
    'maison_entiere': {'chambres': 3, 'salles_de_bain': 2, 'lits_doubles': 2, 'lits_simples': 2, 'petit_dejeuner': 'non'},
    'appartement': {'chambres': 2, 'salles_de_bain': 1, 'lits_doubles': 1, 'lits_simples': 1, 'petit_dejeuner': 'non'},
    'studio': {'chambres': 0, 'salles_de_bain': 1, 'lits_doubles': 1, 'petit_dejeuner': 'non'},
    'chambre_hotel': {'chambres': 1, 'salles_de_bain': 1, 'lits_doubles': 1, 'petit_dejeuner': 'inclus'},
    'auberge': {'chambres': 1, 'salles_de_bain': 1, 'lits_simples': 2, 'petit_dejeuner': 'inclus'},
    'residence': {'chambres': 2, 'salles_de_bain': 2, 'lits_doubles': 2, 'lits_simples': 2, 'petit_dejeuner': 'inclus'},
}
# How to find the place (agent and paid bookings only)
POINTS_REPERE = {
    "Résidence Lagune": "Derrière la pharmacie de Bè Kpota",
    "Hôtel Sarakawa View": "Face à la plage, après le rond-point du port",
}
HORAIRES = {'arrivee_a_partir': '14:00', 'depart_avant': '11:00'}
# Room of the cover and of the interior photos
LEGENDES_DEMO = ['exterieur', 'salon', 'chambre_1', 'salle_de_bain_1', 'chambre_1']

# The other roles, with the password of the demo host
COMPTES = [
    ('voyageur.demo@kwa-ba.com', 'Ama', 'Koffi', 'voyageur'),
    ('agent.demo@kwa-ba.com', 'Yao', 'Agbeko', 'agent'),
    ('admin.demo@kwa-ba.com', 'Afi', 'Lawson', 'admin'),
]


class Command(BaseCommand):
    help = "Crée un compte de démonstration par rôle et des hébergements réalistes publiés (idempotent, hors production)."

    def handle(self, *args, **options):
        refuser_en_production()
        email = os.getenv('DEMO_HOST_EMAIL', 'hote.demo@kwa-ba.com')
        password = os.getenv('DEMO_HOST_PASSWORD', 'Kwa-Ba2026!')

        host, created = users.compte_demo(email, password, first_name='Kossi', last_name='Mensah', role='hote',
                                          is_verified=True)
        if created:
            self.stdout.write(f"Hôte démo créé : {email} / {password}")

        for adresse, prenom, nom, role in COMPTES:
            _, created = users.compte_demo(adresse, password, first_name=prenom, last_name=nom, role=role,
                                           is_verified=True)
            if created:
                self.stdout.write(f"Compte démo créé : {adresse} / {password}")

        added = 0
        for name, type_, city, location, price, _rating, _reviews, guests, photo, amenities, desc in DEMO:
            cover = f"{U}{photo}{Q}"
            latitude, longitude = POSITIONS[name]
            # Public only once verified: a demo listing skips the agent's visit, even if seeded before this rule
            _, was_created = HebergementModel.objects.update_or_create(
                name=name,
                host_id=host.pk,
                defaults={'statut_verification': 'verifiee'},
                create_defaults={
                    'type': type_, 'city': city, 'location': location, 'point_repere': POINTS_REPERE.get(name, ''),
                    'latitude': latitude, 'longitude': longitude,
                    'price_per_night': price,
                    'max_guests': guests, 'image_url': cover,
                    'images': [cover, *INTERIORS], 'amenities': amenities,
                    'legendes_photos': dict(zip([cover, *INTERIORS], LEGENDES_DEMO)),
                    'description': desc, **DETAILS[type_], **HORAIRES,
                    'statut_verification': 'verifiee',
                },
            )
            added += was_created

        self.stdout.write(self.style.SUCCESS(f"{added} hébergement(s) ajouté(s), {len(DEMO)} au total."))
