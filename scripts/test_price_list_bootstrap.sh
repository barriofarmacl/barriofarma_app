#!/usr/bin/env bash
# Whiteboard #97. Desde el bench, sitio desechable con apps recién instaladas,
# sin wizard ni migrate previo. La prueba deja dos ítems para inspección.
set -euo pipefail
site=barriofarma-qa.localhost
module=barriofarma_app.barriofarma_app
check="$module.tests.integration.test_price_list_bootstrap.check_disposable_site"
seed="$module.utils.setup.ensure_barriofarma_company.ensure_barriofarma_operational_records"

bench --site "$site" execute "$check" --args '["preflight"]'
for phase in import verify; do
    bench --site "$site" migrate
    bench --site "$site" execute "$seed"
    bench --site "$site" execute "$check" --args "[\"$phase\"]"
done
