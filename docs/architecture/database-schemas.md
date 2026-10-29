# Schémas de Données PostgreSQL - Mon outil d'accueil

Ce document définit l'architecture de la base de données PostgreSQL de **l'outil**. Il fournit les structures relationnelles et de sécurité pour la persistance des données.

---

## 1. Module Identity (Authentification, Rôles & Espaces de Travail)

Chaque assistante maternelle dispose d'un `workspace` (Espace de Travail) qui isole hermétiquement ses données.

### A. Table `workspaces`
Représente l'espace de travail d'une assistante maternelle.
```sql
CREATE TABLE workspaces (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    capacity INTEGER NOT NULL DEFAULT 4, -- Capacité d'agrément maximale
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
```

### B. Table `users`
Utilisateurs de l'application (Admin/Assistante Maternelle, Collaborateur, Parent).
```sql
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    email VARCHAR(255) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL, -- Argon2id hash
    mfa_secret VARCHAR(128),               -- Clé secrète TOTP pour MFA
    mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
```

### C. Table `user_roles`
```sql
CREATE TYPE role_type AS ENUM ('admin', 'collaborator', 'parent_primary', 'parent_secondary', 'editor', 'support');

CREATE TABLE user_roles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role role_type NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, role)
);
```

### D. Table `invitations`
Invitations à usage unique pour l'inscription des parents ou collaborateurs.
```sql
CREATE TABLE invitations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    email VARCHAR(255) NOT NULL,
    role role_type NOT NULL,
    token VARCHAR(255) UNIQUE NOT NULL, -- Jeton aléatoire et cryptographique
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    used_at TIMESTAMP WITH TIME ZONE,
    created_by UUID REFERENCES users(id)
);
```

---

## 2. Module Families (Familles, Responsables & Contrats)

### A. Table `families`
Chaque famille regroupe un ou plusieurs enfants sous un même dossier administratif.
```sql
CREATE TABLE families (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL, -- ex: "Famille Martin"
    status VARCHAR(50) NOT NULL DEFAULT 'draft', -- 'draft', 'pending', 'active', 'closed'
    reconciliation_keywords TEXT[], -- Mots-clés pour le rapprochement bancaire
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
```

### B. Table `guardians`
Responsables légaux ou parents.
```sql
CREATE TABLE guardians (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    family_id UUID NOT NULL REFERENCES families(id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(id) ON DELETE SET NULL, -- Compte utilisateur lié si connecté
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    phone VARCHAR(50),
    email VARCHAR(255) NOT NULL,
    address TEXT,
    is_primary BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
```

---

## 3. Module Children (Enfants, Santé & Fiches Médicales)

### A. Table `children`
Fiche administrative et médicale de l'enfant.
```sql
CREATE TABLE children (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    family_id UUID NOT NULL REFERENCES families(id) ON DELETE CASCADE,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    birth_date DATE NOT NULL,
    allergies TEXT[],      -- Allergies bloquantes
    restrictions TEXT[],  -- Restrictions médicales/alimentaires
    preferences TEXT[],   -- Préférences ("n'aime pas")
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
```

### B. Table `contacts`
Contacts d'urgence et personnes autorisées à récupérer l'enfant.
```sql
CREATE TABLE contacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    child_id UUID NOT NULL REFERENCES children(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    phone VARCHAR(50) NOT NULL,
    relation VARCHAR(100) NOT NULL, -- ex: "Grand-mère", "Voisin"
    is_authorized_to_pickup BOOLEAN NOT NULL DEFAULT FALSE
);
```

---

## 4. Module Attendance (Planning & Présences)

### A. Table `schedules`
Plannings hebdomadaires de référence (récurrents).
```sql
CREATE TABLE schedules (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    child_id UUID NOT NULL REFERENCES children(id) ON DELETE CASCADE,
    day_of_week INTEGER NOT NULL CHECK (day_of_week BETWEEN 1 AND 7), -- 1: Lundi, 7: Dimanche
    planned_arrival TIME NOT NULL,
    planned_departure TIME NOT NULL,
    effective_from DATE NOT NULL,
    effective_to DATE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
```

### B. Table `attendances`
Présences réelles enregistrées (pointage).
```sql
CREATE TABLE attendances (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    child_id UUID NOT NULL REFERENCES children(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    check_in TIMESTAMP WITH TIME ZONE,
    check_out TIMESTAMP WITH TIME ZONE,
    absence_reason VARCHAR(100), -- Rempli si l'enfant est absent (ex: 'maladie', 'congé')
    correction_reason TEXT,      -- Historique et justification de la correction
    created_by UUID NOT NULL REFERENCES users(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (child_id, date)
);
```

---

## 5. Module Journal (Transmissions & Publications)

### A. Table `journal_drafts`
��€�vénements du quotidien en cours de saisie par l'assistante maternelle (repas, siestes, selles, activités, notes).
```sql
CREATE TABLE journal_drafts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    child_id UUID NOT NULL REFERENCES children(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    event_type VARCHAR(50) NOT NULL, -- 'meal', 'nap', 'hygiene', 'activity', 'comment'
    details JSONB NOT NULL,          -- Détails de l'événement (ex: {portion: "entière", menu_id: "..."})
    internal_note TEXT,              -- Note visible uniquement de l'admin (nounou)
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
```

### B. Table `journal_publications`
Versions parent figées publiées de manière volontaire par l'administrateur.
```sql
CREATE TABLE journal_publications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    family_id UUID NOT NULL REFERENCES families(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    published_version INT NOT NULL DEFAULT 1,
    content JSONB NOT NULL,           -- Projection restreinte à la liste blanche des parents
    published_by UUID NOT NULL REFERENCES users(id),
    published_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (family_id, date, published_version)
);
```
