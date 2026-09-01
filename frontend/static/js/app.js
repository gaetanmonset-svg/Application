/**
 * Application JavaScript principale pour le frontend.
 * Gère les interactions avec l'API backend.
 */

// Configuration de l'API
const API_BASE = window.location.origin;

// État de l'application
let state = {
    contents: [],
    tags: [],
    recommendations: [],
    knowledgeGaps: []
};

// Initialisation de l'application
document.addEventListener('DOMContentLoaded', () => {
    const currentPage = window.location.pathname;
    
    // Initialiser la page en fonction de l'URL
    switch (currentPage) {
        case '/':
        case '/index.html':
            initHomePage();
            break;
        case '/add':
        case '/add.html':
            initAddPage();
            break;
        case '/library':
        case '/library.html':
            initLibraryPage();
            break;
        case '/subjects':
        case '/subjects.html':
            initSubjectsPage();
            break;
        case '/recommendations':
        case '/recommendations.html':
            initRecommendationsPage();
            break;
        case '/rgpd':
        case '/rgpd.html':
            initRGPDPage();
            break;
    }
    
    // Initialiser la navigation
    initNavigation();
    
    // Masquer les modals par défaut
    hideAllModals();
});

/**
 * Initialise la navigation
 */
function initNavigation() {
    const navLinks = document.querySelectorAll('nav a');
    navLinks.forEach(link => {
        link.addEventListener('click', (e) => {
            // Ajouter la classe active
            navLinks.forEach(l => l.classList.remove('active'));
            e.target.classList.add('active');
        });
    });
}

/**
 * Initialise la page d'accueil
 */
async function initHomePage() {
    try {
        // Charger les statistiques
        await loadStats();
        
        // Charger les contenus récents
        await loadRecentContents();
    } catch (error) {
        console.error('Erreur lors du chargement de la page d\'accueil:', error);
        showError('Impossible de charger les données. Veuillez réessayer.');
    }
}

/**
 * Charge les statistiques pour la page d'accueil
 */
async function loadStats() {
    try {
        // Charger tous les contenus
        const contents = await fetchAPI('/api/contents');
        state.contents = contents || [];
        
        // Charger tous les tags
        const tags = await fetchAPI('/api/tags');
        state.tags = tags || [];
        
        // Mettre à jour l'interface
        document.getElementById('content-count').textContent = state.contents.length;
        document.getElementById('tag-count').textContent = state.tags.length;
        
        // Charger les lacunes (pour le compteur)
        const gaps = await fetchAPI('/api/knowledge/gaps');
        state.knowledgeGaps = gaps || [];
        document.getElementById('gap-count').textContent = state.knowledgeGaps.length;
    } catch (error) {
        console.error('Erreur lors du chargement des stats:', error);
    }
}

/**
 * Charge les contenus récents pour la page d'accueil
 */
async function loadRecentContents() {
    const container = document.getElementById('recent-contents-list');
    if (!container) return;
    
    try {
        const contents = await fetchAPI('/api/contents?limit=5');
        if (!contents || contents.length === 0) {
            container.innerHTML = '<p class="text-center">Aucun contenu récent. <a href="/add">Ajoutez-en un !</a></p>';
            return;
        }
        
        container.innerHTML = contents.map(content => `
            <div class="content-item">
                <h3>${escapeHtml(content.title)}</h3>
                <div class="meta">
                    <span>${content.type}</span>
                    <span>${content.date_added || 'Date inconnue'}</span>
                </div>
                ${content.description ? `<p>${escapeHtml(content.description.substring(0, 100))}...</p>` : ''}
                ${content.tags && content.tags.length > 0 ? `
                    <div class="tags">
                        ${content.tags.map(tag => `<span class="tag">${escapeHtml(tag)}</span>`).join('')}
                    </div>
                ` : ''}
            </div>
        `).join('');
    } catch (error) {
        console.error('Erreur lors du chargement des contenus récents:', error);
        container.innerHTML = '<p class="text-center">Erreur de chargement.</p>';
    }
}

/**
 * Initialise la page d'ajout
 */
function initAddPage() {
    const form = document.getElementById('content-form');
    if (!form) return;
    
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        // Valider le formulaire
        if (!validateForm(form)) return;
        
        // Préparer les données
        const formData = new FormData(form);
        const data = {
            title: formData.get('title'),
            url: formData.get('url') || null,
            type: formData.get('type'),
            description: formData.get('description') || null,
            tags: formData.get('tags') ? formData.get('tags').split(',').map(t => t.trim()) : []
        };
        
        try {
            // Envoyer à l'API
            const response = await fetchAPI('/api/contents', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(data)
            });
            
            // Afficher le message de succès
            const successMessage = document.getElementById('success-message');
            if (successMessage) {
                successMessage.style.display = 'block';
                form.reset();
            }
            
            // Rediriger après 2 secondes
            setTimeout(() => {
                window.location.href = '/library';
            }, 2000);
        } catch (error) {
            console.error('Erreur lors de l\'ajout:', error);
            showError('Impossible d\'ajouter le contenu. Veuillez réessayer.');
        }
    });
}

/**
 * Valide le formulaire d'ajout
 */
function validateForm(form) {
    let isValid = true;
    
    // Valider le titre
    const title = form.querySelector('#title');
    const titleError = form.querySelector('#title-error');
    if (!title.value.trim()) {
        titleError.textContent = 'Le titre est obligatoire';
        isValid = false;
    } else {
        titleError.textContent = '';
    }
    
    // Valider le type
    const type = form.querySelector('#type');
    const typeError = form.querySelector('#type-error');
    if (!type.value) {
        typeError.textContent = 'Le type est obligatoire';
        isValid = false;
    } else {
        typeError.textContent = '';
    }
    
    // Valider l'URL (si fournie)
    const url = form.querySelector('#url');
    const urlError = form.querySelector('#url-error');
    if (url.value && !isValidUrl(url.value)) {
        urlError.textContent = 'URL invalide';
        isValid = false;
    } else {
        urlError.textContent = '';
    }
    
    return isValid;
}

/**
 * Vérifie si une URL est valide
 */
function isValidUrl(url) {
    try {
        new URL(url);
        return true;
    } catch (e) {
        return false;
    }
}

/**
 * Initialise la page bibliothèque
 */
async function initLibraryPage() {
    try {
        // Charger les tags pour le filtre
        await loadTagsForFilter();
        
        // Charger les contenus
        await loadLibraryContents();
        
        // Ajouter les écouteurs d'événements
        setupLibraryFilters();
    } catch (error) {
        console.error('Erreur lors de l\'initialisation de la bibliothèque:', error);
        showError('Impossible de charger la bibliothèque.');
    }
}

/**
 * Charge les tags pour le filtre de la bibliothèque
 */
async function loadTagsForFilter() {
    const select = document.getElementById('tag-filter');
    if (!select) return;
    
    try {
        const tags = await fetchAPI('/api/tags');
        if (tags && tags.length > 0) {
            tags.forEach(tag => {
                const option = document.createElement('option');
                option.value = tag.name;
                option.textContent = tag.name;
                select.appendChild(option);
            });
        }
    } catch (error) {
        console.error('Erreur lors du chargement des tags:', error);
    }
}

/**
 * Charge les contenus de la bibliothèque
 */
async function loadLibraryContents(tag = '', type = '', search = '') {
    const container = document.getElementById('content-grid');
    if (!container) return;
    
    try {
        container.innerHTML = '<div class="loading">Chargement...</div>';
        
        let url = '/api/contents';
        if (tag || type || search) {
            url += '?';
            if (tag) url += `tag=${encodeURIComponent(tag)}&`;
            if (type) url += `type=${encodeURIComponent(type)}&`;
        }
        
        const contents = await fetchAPI(url);
        state.contents = contents || [];
        
        if (state.contents.length === 0) {
            container.innerHTML = '<p class="text-center">Aucun contenu trouvé.</p>';
            return;
        }
        
        // Filtrer par recherche (côté client pour plus de flexibilité)
        let filteredContents = state.contents;
        if (search) {
            const searchLower = search.toLowerCase();
            filteredContents = state.contents.filter(content => 
                content.title.toLowerCase().includes(searchLower) ||
                content.description?.toLowerCase().includes(searchLower) ||
                content.tags?.some(tag => tag.toLowerCase().includes(searchLower))
            );
        }
        
        container.innerHTML = filteredContents.map(content => `
            <div class="content-card">
                <div class="card-header">
                    <h3>${escapeHtml(content.title)}</h3>
                </div>
                <div class="card-body">
                    ${content.description ? `<p>${escapeHtml(content.description.substring(0, 150))}${content.description.length > 150 ? '...' : ''}</p>` : ''}
                    ${content.tags && content.tags.length > 0 ? `
                        <div class="tags">
                            ${content.tags.map(tag => `<span class="tag">${escapeHtml(tag)}</span>`).join('')}
                        </div>
                    ` : ''}
                </div>
                <div class="card-footer">
                    <span>${content.type}</span>
                    <span>${content.date_added || 'Date inconnue'}</span>
                </div>
            </div>
        `).join('');
    } catch (error) {
        console.error('Erreur lors du chargement des contenus:', error);
        container.innerHTML = '<p class="text-center">Erreur de chargement.</p>';
    }
}

/**
 * Configure les filtres de la bibliothèque
 */
function setupLibraryFilters() {
    // Filtre par type
    const typeFilter = document.getElementById('type-filter');
    if (typeFilter) {
        typeFilter.addEventListener('change', () => {
            loadLibraryContents(
                document.getElementById('tag-filter')?.value || '',
                typeFilter.value,
                document.getElementById('search-filter')?.value || ''
            );
        });
    }
    
    // Filtre par tag
    const tagFilter = document.getElementById('tag-filter');
    if (tagFilter) {
        tagFilter.addEventListener('change', () => {
            loadLibraryContents(
                tagFilter.value,
                document.getElementById('type-filter')?.value || '',
                document.getElementById('search-filter')?.value || ''
            );
        });
    }
    
    // Recherche
    const searchFilter = document.getElementById('search-filter');
    if (searchFilter) {
        // Recherche en temps réel avec un délai
        let searchTimeout;
        searchFilter.addEventListener('input', () => {
            clearTimeout(searchTimeout);
            searchTimeout = setTimeout(() => {
                loadLibraryContents(
                    document.getElementById('tag-filter')?.value || '',
                    document.getElementById('type-filter')?.value || '',
                    searchFilter.value
                );
            }, 500);
        });
    }
}

/**
 * Initialise la page Mes Sujets
 */
async function initSubjectsPage() {
    try {
        // Charger les lacunes de connaissance
        await loadKnowledgeGaps();
        
        // Charger les tags pour le nuage
        await loadTagsForSubjects();
        
        // Ajouter les écouteurs
        setupSubjectsActions();
    } catch (error) {
        console.error('Erreur lors de l\'initialisation des sujets:', error);
        showError('Impossible de charger les sujets.');
    }
}

/**
 * Charge les lacunes de connaissance
 */
async function loadKnowledgeGaps() {
    try {
        const gaps = await fetchAPI('/api/knowledge/gaps');
        state.knowledgeGaps = gaps || [];
        
        // Calculer le niveau de connaissance moyen
        const avgConfidence = state.knowledgeGaps.reduce((sum, gap) => sum + gap.confidence, 0) / state.knowledgeGaps.length;
        const avgConfidencePercent = isNaN(avgConfidence) ? 0 : Math.round(avgConfidence);
        
        // Mettre à jour l'interface
        const progressBar = document.getElementById('avg-knowledge');
        const progressText = document.getElementById('avg-knowledge-text');
        
        if (progressBar && progressText) {
            progressBar.style.width = `${avgConfidencePercent}%`;
            progressText.textContent = `${avgConfidencePercent}%`;
        }
    } catch (error) {
        console.error('Erreur lors du chargement des lacunes:', error);
    }
}

/**
 * Charge les tags pour la page des sujets
 */
async function loadTagsForSubjects() {
    try {
        const tags = await fetchAPI('/api/tags');
        if (!tags || tags.length === 0) {
            return;
        }
        
        // Classer les tags par niveau de confiance (à implémenter plus tard)
        // Pour l'instant, on les affiche tous dans "Sujets en cours"
        const masteredContainer = document.getElementById('mastered-subjects');
        const learningContainer = document.getElementById('learning-subjects');
        const gapContainer = document.getElementById('gap-subjects');
        
        if (masteredContainer) {
            masteredContainer.innerHTML = tags.slice(0, 5).map(tag => `
                <span class="tag">${escapeHtml(tag.name)}</span>
            `).join('');
        }
        
        if (learningContainer) {
            learningContainer.innerHTML = tags.slice(5, 10).map(tag => `
                <span class="tag">${escapeHtml(tag.name)}</span>
            `).join('');
        }
        
        if (gapContainer) {
            gapContainer.innerHTML = tags.slice(10, 15).map(tag => `
                <span class="tag">${escapeHtml(tag.name)}</span>
            `).join('');
        }
    } catch (error) {
        console.error('Erreur lors du chargement des tags pour les sujets:', error);
    }
}

/**
 * Configure les actions de la page des sujets
 */
function setupSubjectsActions() {
    const refreshBtn = document.getElementById('refresh-knowledge');
    if (refreshBtn) {
        refreshBtn.addEventListener('click', async () => {
            await loadKnowledgeGaps();
            await loadTagsForSubjects();
            showSuccess('Analyse rafraîchie !');
        });
    }
}

/**
 * Initialise la page des recommandations
 */
async function initRecommendationsPage() {
    try {
        // Charger les recommandations
        await loadRecommendations();
        
        // Ajouter les écouteurs
        setupRecommendationsFilters();
    } catch (error) {
        console.error('Erreur lors de l\'initialisation des recommandations:', error);
        showError('Impossible de charger les recommandations.');
    }
}

/**
 * Charge les recommandations
 */
async function loadRecommendations() {
    const container = document.getElementById('recommendation-list');
    const noRecommendations = document.getElementById('no-recommendations');
    
    if (!container) return;
    
    try {
        container.innerHTML = '<div class="loading">Analyse en cours...</div>';
        
        // Pour l'instant, on affiche un message car le backend n'a pas encore
        // d'algorithme de recommandation implémenté
        // À améliorer plus tard
        container.innerHTML = `
            <div class="recommendation-item">
                <h3>🔍 Pas encore de recommandations</h3>
                <p>Ajoutez plus de contenus pour que nous puissions vous suggérer des éléments pertinents.</p>
                <p class="reason">Cette fonctionnalité sera activée dès que vous aurez au moins 5 contenus.</p>
            </div>
        `;
        
        // Masquer le message "aucune recommandation"
        if (noRecommendations) {
            noRecommendations.style.display = 'none';
        }
    } catch (error) {
        console.error('Erreur lors du chargement des recommandations:', error);
        container.innerHTML = '<p class="text-center">Erreur de chargement.</p>';
    }
}

/**
 * Configure les filtres des recommandations
 */
function setupRecommendationsFilters() {
    const refreshBtn = document.getElementById('refresh-recommendations');
    if (refreshBtn) {
        refreshBtn.addEventListener('click', async () => {
            await loadRecommendations();
        });
    }
}

/**
 * Initialise la page RGPD
 */
function initRGPDPage() {
    // Exporter en JSON
    const exportJsonBtn = document.getElementById('export-json');
    if (exportJsonBtn) {
        exportJsonBtn.addEventListener('click', async () => {
            await exportData('json');
        });
    }
    
    // Exporter en CSV
    const exportCsvBtn = document.getElementById('export-csv');
    if (exportCsvBtn) {
        exportCsvBtn.addEventListener('click', async () => {
            await exportData('csv');
        });
    }
    
    // Supprimer tout
    const deleteAllBtn = document.getElementById('delete-all');
    const modal = document.getElementById('confirmation-modal');
    const cancelBtn = document.getElementById('cancel-delete');
    const confirmBtn = document.getElementById('confirm-delete');
    
    if (deleteAllBtn && modal && cancelBtn && confirmBtn) {
        deleteAllBtn.addEventListener('click', () => {
            showModal('confirmation-modal');
        });
        
        cancelBtn.addEventListener('click', () => {
            hideAllModals();
        });
        
        confirmBtn.addEventListener('click', async () => {
            try {
                const response = await fetchAPI('/api/rgpd/delete-all', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({ confirm: true })
                });
                
                hideAllModals();
                showSuccess('Toutes vos données ont été supprimées.');
                
                // Rediriger vers la page d'accueil après suppression
                setTimeout(() => {
                    window.location.href = '/';
                }, 2000);
            } catch (error) {
                console.error('Erreur lors de la suppression:', error);
                showError('Impossible de supprimer les données.');
                hideAllModals();
            }
        });
    }
    
    // Modal d'export
    const closeExportBtn = document.getElementById('close-export');
    if (closeExportBtn) {
        closeExportBtn.addEventListener('click', () => {
            hideAllModals();
        });
    }
}

/**
 * Exporte les données
 */
async function exportData(format) {
    try {
        const response = await fetchAPI(`/api/rgpd/export?format=${format}`);
        
        const exportModal = document.getElementById('export-modal');
        const exportDataTextarea = document.getElementById('export-data');
        const closeBtn = document.getElementById('close-export');
        
        if (exportModal && exportDataTextarea) {
            if (format === 'json') {
                exportDataTextarea.value = JSON.stringify(response.data, null, 2);
            } else {
                // Pour CSV, on affiche un message simplifié
                exportDataTextarea.value = 'Données exportées au format CSV.\n\n' +
                    Object.entries(response.data).map(([key, value]) => 
                        `=== ${key} ===\n${value}\n`
                    ).join('');
            }
            
            showModal('export-modal');
        }
        
        if (closeBtn) {
            closeBtn.addEventListener('click', () => {
                exportModal.style.display = 'none';
            });
        }
    } catch (error) {
        console.error('Erreur lors de l\'export:', error);
        showError('Impossible d\'exporter les données.');
    }
}

/**
 * Affiche un message d'erreur
 */
function showError(message) {
    const errorElement = document.createElement('div');
    errorElement.className = 'error-message';
    errorElement.innerHTML = `<i class="fas fa-exclamation-circle"></i> ${message}`;
    errorElement.style.cssText = `
        position: fixed;
        bottom: 20px;
        right: 20px;
        background-color: var(--danger);
        color: white;
        padding: 15px 20px;
        border-radius: var(--border-radius-sm);
        box-shadow: 0 2px 10px rgba(0,0,0,0.2);
        z-index: 1000;
        animation: slideIn 0.3s;
        display: flex;
        align-items: center;
        gap: 10px;
    `;
    
    document.body.appendChild(errorElement);
    
    // Supprimer après 5 secondes
    setTimeout(() => {
        errorElement.remove();
    }, 5000);
}

/**
 * Affiche un message de succès
 */
function showSuccess(message) {
    const successElement = document.createElement('div');
    successElement.className = 'success-message';
    successElement.innerHTML = `<i class="fas fa-check-circle"></i> ${message}`;
    successElement.style.cssText = `
        position: fixed;
        bottom: 20px;
        right: 20px;
        background-color: var(--success);
        color: white;
        padding: 15px 20px;
        border-radius: var(--border-radius-sm);
        box-shadow: 0 2px 10px rgba(0,0,0,0.2);
        z-index: 1000;
        animation: slideIn 0.3s;
        display: flex;
        align-items: center;
        gap: 10px;
    `;
    
    document.body.appendChild(successElement);
    
    // Supprimer après 5 secondes
    setTimeout(() => {
        successElement.remove();
    }, 5000);
}

/**
 * Cache toutes les modales
 */
function hideAllModals() {
    const modals = document.querySelectorAll('.modal');
    modals.forEach(modal => {
        modal.classList.add('hidden');
    });
}

/**
 * Affiche une modale
 */
function showModal(modalId) {
    const modal = document.getElementById(modalId);
    if (modal) {
        modal.classList.remove('hidden');
    }
}

/**
 * Effectue une requête à l'API
 */
async function fetchAPI(endpoint, options = {}) {
    const url = `${API_BASE}${endpoint}`;
    
    try {
        const response = await fetch(url, options);
        
        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.error || `Erreur ${response.status}`);
        }
        
        return await response.json();
    } catch (error) {
        console.error(`Erreur lors de la requête à ${url}:`, error);
        throw error;
    }
}

/**
 * Échappe les caractères HTML pour éviter les XSS
 */
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Exporter les fonctions pour les tests
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        fetchAPI,
        escapeHtml,
        validateForm,
        isValidUrl
    };
}
