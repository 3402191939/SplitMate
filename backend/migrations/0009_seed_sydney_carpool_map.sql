-- Data source: © OpenStreetMap contributors, ODbL 1.0.
-- https://www.openstreetmap.org/copyright
-- Road distances calculated using OSRM driving routing.
-- Undirected weight: mean of both directions, rounded to 10 metres.
-- Display labels denote approximate areas for the sample route graph.

INSERT INTO locations (name)
VALUES
    ('Central Station'),
    ('Town Hall Station'),
    ('Wynyard Station'),
    ('Circular Quay (Customs House)'),
    ('Kings Cross Station'),
    ('Bondi Junction Station'),
    ('Bondi Beach'),
    ('Kensington (High Street)'),
    ('Randwick Light Rail'),
    ('Coogee Beach'),
    ('Green Square Station'),
    ('Mascot Station'),
    ('Sydney Airport T1 (Arrival Court)'),
    ('Redfern Station'),
    ('Newtown Station'),
    ('Camperdown precinct'),
    ('Broadway Sydney'),
    ('Glebe Library'),
    ('Pyrmont Bay Light Rail'),
    ('North Sydney Station')
ON CONFLICT (name) DO NOTHING;

INSERT INTO location_edges (
    location_a_id,
    location_b_id,
    distance_m
)
SELECT
    LEAST(a.id, b.id),
    GREATEST(a.id, b.id),
    links.distance_m
FROM (
    VALUES
        -- CBD
        ('Central Station', 'Town Hall Station', 1930),
        ('Town Hall Station', 'Wynyard Station', 1430),
        ('Wynyard Station', 'Circular Quay (Customs House)', 1030),

        -- North Sydney
        ('Wynyard Station', 'North Sydney Station', 3750),
        ('Circular Quay (Customs House)', 'North Sydney Station', 4130),

        -- Kings Cross / Bondi
        ('Town Hall Station', 'Kings Cross Station', 1610),
        ('Central Station', 'Kings Cross Station', 2890),
        ('Circular Quay (Customs House)', 'Kings Cross Station', 2380),
        ('Kings Cross Station', 'Bondi Junction Station', 3980),
        ('Bondi Junction Station', 'Bondi Beach', 2790),

        -- Randwick / Coogee / Kensington
        ('Bondi Junction Station', 'Randwick Light Rail', 3620),
        ('Bondi Beach', 'Coogee Beach', 5150),
        ('Randwick Light Rail', 'Coogee Beach', 1910),
        ('Kensington (High Street)', 'Randwick Light Rail', 2150),
        ('Kensington (High Street)', 'Coogee Beach', 3730),
        ('Central Station', 'Kensington (High Street)', 5520),

        -- Green Square / Mascot / Airport
        ('Kensington (High Street)', 'Green Square Station', 4210),
        ('Central Station', 'Green Square Station', 3100),
        ('Green Square Station', 'Mascot Station', 2840),
        ('Mascot Station', 'Sydney Airport T1 (Arrival Court)', 5350),

        -- Redfern / Newtown / Camperdown precinct
        ('Central Station', 'Redfern Station', 2000),
        ('Green Square Station', 'Redfern Station', 2460),
        ('Redfern Station', 'Newtown Station', 2590),
        ('Redfern Station', 'Camperdown precinct', 1430),
        ('Newtown Station', 'Camperdown precinct', 2240),
        ('Mascot Station', 'Newtown Station', 3780),

        -- Broadway / Glebe / Pyrmont
        ('Camperdown precinct', 'Broadway Sydney', 1580),
        ('Central Station', 'Broadway Sydney', 2510),
        ('Broadway Sydney', 'Glebe Library', 1700),
        ('Glebe Library', 'Pyrmont Bay Light Rail', 2120),
        ('Wynyard Station', 'Pyrmont Bay Light Rail', 2420),
        ('Town Hall Station', 'Pyrmont Bay Light Rail', 2130)

) AS links(name_a, name_b, distance_m)

JOIN locations AS a ON a.name = links.name_a
JOIN locations AS b ON b.name = links.name_b

ON CONFLICT (location_a_id, location_b_id)
DO UPDATE SET distance_m = EXCLUDED.distance_m;