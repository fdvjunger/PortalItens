IF COL_LENGTH('dbo.spec_catalog_items', 'masterlist_id') IS NULL
BEGIN
    ALTER TABLE dbo.spec_catalog_items ADD masterlist_id BIGINT NULL;
END;
GO

IF COL_LENGTH('dbo.spec_items', 'masterlist_id') IS NULL
   AND OBJECT_ID('dbo.spec_items', 'U') IS NOT NULL
BEGIN
    ALTER TABLE dbo.spec_items ADD masterlist_id BIGINT NULL;
END;
GO

IF OBJECT_ID('dbo.spec_catalog_items', 'U') IS NOT NULL
   AND NOT EXISTS (
        SELECT 1 FROM sys.indexes
        WHERE name = 'idx_spec_catalog_items_masterlist_id'
          AND object_id = OBJECT_ID('dbo.spec_catalog_items')
   )
BEGIN
    CREATE INDEX idx_spec_catalog_items_masterlist_id
    ON dbo.spec_catalog_items (masterlist_id);
END;
GO

IF OBJECT_ID('dbo.spec_items', 'U') IS NOT NULL
   AND NOT EXISTS (
        SELECT 1 FROM sys.indexes
        WHERE name = 'idx_spec_items_masterlist_id'
          AND object_id = OBJECT_ID('dbo.spec_items')
   )
BEGIN
    CREATE INDEX idx_spec_items_masterlist_id
    ON dbo.spec_items (masterlist_id);
END;
GO
