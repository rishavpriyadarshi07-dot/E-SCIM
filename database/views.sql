-- =====================================================================
-- views.sql  -  database views used by E-SCIM
-- RE-RUN SAFE (CREATE OR REPLACE VIEW). Run after schema.sql.
-- =====================================================================
USE retail_system;

-- Active_Shipment_Tracking
-- Same five columns and the same LEFT JOIN as the Review-2 view.
-- One deliberate change: the WHERE clause also excludes 'Cancelled'
-- shipments (the application introduces that status when an order is
-- cancelled), so only genuinely active shipments are listed.
CREATE OR REPLACE VIEW Active_Shipment_Tracking AS
SELECT s.Tracking_Number,
       s.Carrier,
       s.Shipment_Status,
       d.Delivery_Status,
       d.Delivery_Address
FROM SHIPMENT s
LEFT JOIN DELIVERY d ON s.Shipment_ID = d.Shipment_ID
WHERE s.Shipment_Status NOT IN ('Delivered', 'Cancelled');
