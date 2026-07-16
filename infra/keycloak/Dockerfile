FROM quay.io/keycloak/keycloak:26.0

# Bakea el realm de prod en la imagen: --import-realm es idempotente
# (si el realm ya existe en la DB, Keycloak lo deja intacto, no lo pisa),
# así que sirve tanto para bootstrap inicial como para recrear el realm
# completo si la DB de Keycloak se pierde/recrea.
COPY realm-export.prod.json /opt/keycloak/data/import/rh-talent-realm.json

# start (no start-dev): modo producción real, requiere KC_HOSTNAME y
# KC_PROXY_HEADERS configurados vía env vars en Railway (ver checklist).
CMD ["start", "--import-realm"]
