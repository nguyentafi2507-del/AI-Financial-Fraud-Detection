# 10 — Repository Structure

Cấu trúc đề xuất cho project:

```text
AI-Financial-Fraud-Detection/
│
├── docs/
│   ├── 00_project_overview.md
│   ├── 01_problem_statement_and_scope.md
│   ├── 02_dataset_research.md
│   ├── 03_roadmap.md
│   ├── 04_system_architecture.md
│   ├── 05_ai_model_design.md
│   ├── 06_behavioral_features.md
│   ├── 07_data_and_database_design.md
│   ├── 08_api_specification.md
│   ├── 09_environment_and_setup.md
│   ├── 10_repository_structure.md
│   ├── 11_testing_and_evaluation.md
│   ├── 12_acceptance_criteria.md
│   ├── 13_implementation_checklist.md
│   ├── 14_risks_and_limitations.md
│   ├── 15_git_workflow.md
│   ├── 16_demo_and_cv.md
│   ├── 17_glossary.md
│   ├── technical_design.md
│   └── decision_log.md
│
├── data/
│   ├── raw/
│   ├── processed/
│   └── README.md
│
├── notebooks/
│   ├── 01_eda.ipynb
│   ├── 02_behavioral_analysis.ipynb
│   ├── 03_xgboost_training.ipynb
│   └── 04_gru_autoencoder.ipynb
│
├── src/
│   ├── data/
│   │   ├── loader.py
│   │   └── preprocessing.py
│   ├── behavioral/
│   │   ├── profiler.py
│   │   └── feature_extractor.py
│   ├── models/
│   │   ├── xgboost_model.py
│   │   ├── gru_autoencoder.py
│   │   └── inference.py
│   ├── detection/
│   │   ├── rule_engine.py
│   │   └── risk_engine.py
│   ├── recommendations/
│   │   └── recommendation_engine.py
│   └── common/
│       ├── config.py
│       └── logging_config.py
│
├── api/
│   ├── main.py
│   ├── routes/
│   ├── schemas/
│   └── services/
│
├── database/
│   ├── models.py
│   ├── connection.py
│   └── repositories/
│
├── dashboard/
│   └── app.py
│
├── artifacts/
│   ├── ml/
│   └── dl/
│
├── tests/
│   ├── unit/
│   ├── integration/
│   └── e2e/
│
├── reports/
│   ├── figures/
│   ├── model_evaluation.md
│   └── leakage_audit.md
│
├── .env.example
├── .gitignore
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## Trách nhiệm thư mục

- `docs/`: tài liệu thiết kế, kế hoạch và quyết định.
- `data/`: dữ liệu raw/processed; không commit dataset lớn.
- `notebooks/`: nghiên cứu, EDA và training experiments.
- `src/`: code tái sử dụng, không phụ thuộc notebook.
- `api/`: HTTP interface.
- `database/`: schema, connection và repository.
- `dashboard/`: UI.
- `artifacts/`: model/preprocessor đã train.
- `tests/`: kiểm thử.
- `reports/`: kết quả đánh giá và hình ảnh.

## Quy tắc quan trọng

Notebook dùng để thử nghiệm. Khi logic ổn định, chuyển logic cần tái sử dụng sang `src/`. API không nên import một notebook để inference.
