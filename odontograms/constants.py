FDI_TEETH = tuple(
    (str(quadrant * 10 + tooth), str(quadrant * 10 + tooth))
    for quadrant, last_tooth in (
        (1, 8),
        (2, 8),
        (3, 8),
        (4, 8),
        (5, 5),
        (6, 5),
        (7, 5),
        (8, 5),
    )
    for tooth in range(1, last_tooth + 1)
)
