.PHONY: install lint format run test

install:
	conda env create -f environment.yml

lint:
	flake8 .

format:
	black .

run:
	python -m gamescout.main

test:
	pytest
	
dashboard:
	streamlit run app/dashboard.py