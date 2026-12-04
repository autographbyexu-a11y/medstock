# Database Entity-Relationship (ER) Diagram

This ER diagram reflects the exact 7-table schema defined in `models/database_models.py`, including primary keys (`PK`), foreign keys (`FK`), unique keys (`UK`), and database constraints (`CheckConstraint` and `UniqueConstraint`).

```mermaid
erDiagram
    MEDICINES ||--o{ BATCHES : "has stock batches"
    SUPPLIERS ||--o{ BATCHES : "supplies"
    MEDICINES ||--o{ SALE_ITEMS : "sold in"
    SALES ||--o{ SALE_ITEMS : "contains lines"
    BATCHES ||--o{ SALE_ITEMS : "allocated via FEFO"
    SUPPLIERS ||--o{ PURCHASES : "fulfills"
    MEDICINES ||--o{ PURCHASES : "purchased as"
    BATCHES ||--o{ PURCHASES : "received as"
    MEDICINES ||--o{ STOCK_MOVEMENTS : "tracks ledger"
    BATCHES ||--o{ STOCK_MOVEMENTS : "audited in"

    MEDICINES {
        int medicine_id PK
        string medicine_code UK
        string medicine_name
        string category
        string unit
        float minimum_stock_level
        int default_lead_time_days
        datetime created_at
        bool is_demo
    }

    SUPPLIERS {
        int supplier_id PK
        string supplier_name UK
        string contact_information
        int lead_time_days
        bool is_demo
    }

    BATCHES {
        int batch_id PK
        int medicine_id FK
        int supplier_id FK
        string batch_number UK
        date purchase_date
        date expiry_date
        float quantity_received
        float quantity_on_hand
        float unit_cost
        bool is_demo
    }

    SALES {
        int sale_id PK
        date sale_date
        string invoice_number UK
        bool is_demo
    }

    SALE_ITEMS {
        int sale_item_id PK
        int sale_id FK
        int medicine_id FK
        float quantity_sold
        float selling_price
        int allocated_batch_id FK "nullable for historical logs"
        float allocated_quantity
    }

    PURCHASES {
        int purchase_id PK
        int supplier_id FK
        date purchase_date
        int medicine_id FK
        int batch_id FK
        float quantity_purchased
        float cost
        bool is_demo
    }

    STOCK_MOVEMENTS {
        int movement_id PK
        int medicine_id FK
        int batch_id FK
        string movement_type
        float quantity "signed delta != 0"
        datetime movement_date
        string reference
        text notes
    }
```

## Database-Level Constraints Enforced in Schema
- `batches`: `UniqueConstraint("medicine_id", "batch_number")`, `quantity_received > 0`, `quantity_on_hand >= 0` (prevents negative stock at SQL engine level), `unit_cost >= 0`, and `expiry_date > purchase_date`.
- `medicines`: `minimum_stock_level >= 0`, `default_lead_time_days >= 0`, unique `medicine_code`.
- `suppliers`: `lead_time_days >= 0`, unique `supplier_name`.
- `sale_items`: `quantity_sold > 0`, `selling_price >= 0`, `allocated_quantity >= 0`, `ondelete="CASCADE"` from `sales`, `ondelete="RESTRICT"` from `medicines` and `batches`.
- `stock_movements`: `quantity != 0`, linked via `RESTRICT` foreign keys to `medicines` and `batches`.
