.DEFAULT_GOAL := check
.PHONY: check scan simulate init plan deploy verify destroy cost
init:
	terraform init -lockfile=readonly

check:
	terraform fmt -recursive -check
	terraform init -backend=false -lockfile=readonly
	terraform validate
	python3 -m unittest discover -s tests

scan:
	docker run --rm --network none -v "$(CURDIR):/src:ro" bridgecrew/checkov:3.2.495 -d /src --skip-download --skip-results-upload --framework terraform --check CKV_AWS_53,CKV_AWS_54,CKV_AWS_55,CKV_AWS_56,CKV2_AWS_6 --compact

simulate:
	python3 scripts/simulate.py

plan: init
	terraform plan

deploy: scan init
	terraform plan -out=.terraform/lab.tfplan
	python3 scripts/preflight.py .terraform/lab.tfplan
	@printf 'Apply the displayed sandbox plan? Type deploy: '; read answer && test "$$answer" = deploy
	terraform apply .terraform/lab.tfplan

verify:
	python3 scripts/verify.py

destroy: init
	terraform destroy

cost:
	infracost breakdown --path . --show-skipped
