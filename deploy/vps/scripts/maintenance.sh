#!/usr/bin/env bash
# Scheduled tasks (cron): scripts/maintenance.sh flush-tokens | renew-certs
# By hand on the preprod: scripts/maintenance.sh seed-demo | seed-finance
source "$(dirname "$0")/lib.sh"

case "${1:-}" in
  flush-tokens)
    # Expired JWT tokens of the blacklist (otherwise the table grows with every login)
    [ -f .deploy.env ] || { log "Pas encore déployé"; exit 0; }
    kwaba_compose run --rm --no-deps api python manage.py flushexpiredtokens
    log "Jetons expirés purgés"
    # Temporary admins who no longer sign in: those who do lose their rights at their next request
    kwaba_compose run --rm --no-deps api python manage.py retirer_admins_expires
    # Owner role: the application may not delete a line of the log
    kwaba_compose run --rm --no-deps migrate python manage.py purge_activity
    log "Journal d'activité purgé (plus de 12 mois)"
    ;;
  renew-certs)
    kwaba_compose --profile tools run --rm certbot renew --webroot -w /var/www/certbot --quiet
    if [ -f .deploy.env ]; then kwaba_compose exec -T nginx nginx -s reload; fi
    log "Certificats vérifiés"
    ;;
  seed-demo)
    # Fictional listings, NGOs and accounts: both commands refuse the production domain (server/config/demo.py)
    [ -f .deploy.env ] || { log "Pas encore déployé"; exit 1; }
    kwaba_compose run --rm --no-deps api python manage.py seed_demo
    kwaba_compose run --rm --no-deps api python manage.py seed_give_demo
    # Seaside boards of the coastal demo establishments (Kwa-Ba Evasion): after seed_demo, which creates them
    kwaba_compose run --rm --no-deps api python manage.py seed_evasion_demo
    # Public events of the ticketing
    kwaba_compose run --rm --no-deps api python manage.py seed_billetterie_demo
    log "Données de démonstration prêtes"
    ;;
  seed-billetterie)
    # Ten fictional public events, to try the ticketing alone. Refuses the production domain (server/config/demo.py)
    [ -f .deploy.env ] || { log "Pas encore déployé"; exit 1; }
    kwaba_compose run --rm --no-deps api python manage.py seed_billetterie_demo
    log "Événements fictifs prêts"
    ;;
  seed-finance)
    # Months of paid, cancelled, paid-out and refunded stays through the real flows (FedaPay simulated), for the
    # Finance heading. Append only ledger: these lines stay. Refuses the production domain (server/config/demo.py)
    [ -f .deploy.env ] || { log "Pas encore déployé"; exit 1; }
    kwaba_compose run --rm --no-deps api python manage.py seed_finance_demo "${@:2}"
    log "Données financières de test prêtes"
    ;;
  *)
    echo "usage: maintenance.sh flush-tokens | renew-certs | seed-demo | seed-billetterie | seed-finance [--mois N] [--par-jour N] [--depenses-seulement]" >&2
    exit 2
    ;;
esac
