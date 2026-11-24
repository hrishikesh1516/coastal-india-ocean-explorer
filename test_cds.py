import cdsapi

c = cdsapi.Client()

c.retrieve(
    'reanalysis-oras5',
    {
        'product_type': 'consolidated',
        'variable': [
            'potential_temperature', 'salinity'
        ],
        'vertical_resolution': 'all_levels',
        'year': '2010',
        'month': '01',
    },
    'test_oras5.zip')
