-- CCHEN produce tres radiofármacos. Los demás se desactivan, nunca se borran.
UPDATE rf_isotopes SET activo = FALSE
 WHERE symbol NOT IN ('Tc-99m', 'I-131', 'F-18');
UPDATE rf_isotopes SET activo = TRUE
 WHERE symbol IN ('Tc-99m', 'I-131', 'F-18');

UPDATE rf_isotopes SET color_hex = '#0F69B4', vida_media_h = 6.02
 WHERE symbol = 'Tc-99m';
UPDATE rf_isotopes SET color_hex = '#0F766E', vida_media_h = 192.0
 WHERE symbol = 'I-131';
UPDATE rf_isotopes SET color_hex = '#C88A04', vida_media_h = 1.83
 WHERE symbol = 'F-18';
