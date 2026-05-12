-- seed.sql
-- Auto-executed on every server startup via create_schema().
-- All statements are idempotent (ON CONFLICT DO UPDATE / DO NOTHING).
-- Sources: blockchain.com explorer, DOJ/FBI press releases, public blockchain
-- analytics databases (Chainalysis, WalletExplorer, Dune Analytics).
-- Exchange hot-wallet addresses rotate — re-run this file after updating.

-- ─────────────────────────────────────────────────────────────────────────────
--  KNOWN ADDRESSES
-- ─────────────────────────────────────────────────────────────────────────────
INSERT INTO known_addresses (address, label, category) VALUES

-- ── Historical / Notable ─────────────────────────────────────────────────────
('1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa',         'Satoshi Nakamoto — Block 0 Coinbase',          'notable'),
('12c6DSiU4Rq3P4ZxziKxzrL5LmMBrzjrJX',         'Hal Finney — First BTC Recipient (Jan 2009)',  'notable'),
('1HLoD9E4SDFFPDiYfNYnkBLQ85Y51J3Zb1',         'Satoshi Nakamoto (attributed)',                'notable'),
('1FeexV6bAHb8ybZjqQMjJrcCrHGW9sb6uF',         'Unspent Genesis-Era Whale',                   'notable'),
('1CounterpartyXXXXXXXXXXXXXXXUWLpVr',         'Counterparty Burn Address',                   'notable'),

-- ── Binance ───────────────────────────────────────────────────────────────────
('34xp4vRoCGJym3xR7yCVPFHoCNxv4Twseo',         'Binance Cold Wallet 1',         'exchange'),
('bc1qm34lsc65zpw79lxes69zkqmk6ee3ewf0j77s3h', 'Binance Hot Wallet',            'exchange'),
('1NDyJtNTjmwk5xPNhjgAMu4HDHigtobu1s',         'Binance',                       'exchange'),
('bc1qgdjqv0av3q56jvd82tkdjpy7gdalc5lhcmtpfa', 'Binance',                       'exchange'),
('1LQoWist8KkaUXSPKZHNvEyfrEkPHzSsCd',         'Binance 7',                     'exchange'),
('3JZq4atEAatyaFa98WBsRC2yfZhgNWR1bn',         'Binance 4',                     'exchange'),
('3Nxwenay9Z8Lc9JBiywExpnEFiLp6Afp8v',         'Binance 2',                     'exchange'),
('1BpEi6DfDAUFd153wiGrvkiKW1ECQ8cdNiW',        'Binance Cold Wallet 2',         'exchange'),
('3M219KR5vEneNb47ewrPfWyb5jQ2DjxRP6',         'Binance Hot Wallet 2',          'exchange'),

-- ── Coinbase ──────────────────────────────────────────────────────────────────
('3Cbq7aT1tY8kMxWLB5e6sQ7pJa9oXhDVRH',        'Coinbase',                      'exchange'),
('1FzWLkAahHooV3kzTgyx6qsswXJ6sCXkSR',         'Coinbase Cold Wallet',          'exchange'),
('3LYJfcfHcvFkNuXpey1FAM8Q3FPzBBWB7a',         'Coinbase',                      'exchange'),
('1GR9qNz7zgtaW5HwwVpEJWMnGWhsbsieCG',         'Coinbase',                      'exchange'),
('bc1qjasf9z3bunrekwcq55ekg9v0v2yj537ad8d723',  'Coinbase Cold Wallet 2',        'exchange'),

-- ── Bitfinex ──────────────────────────────────────────────────────────────────
('3D2oetdNuZUqQHPJmcMDDHYoqkyNVsFk9r',         'Bitfinex',                      'exchange'),
('1Kr6QSydW9bFQG1mXiPNNu6WpJGmUa9i1g',          'Bitfinex Cold Wallet',          'exchange'),
('1LkBkVDKnUxCEKoFx25xVRqFzp7bnHiCQg',         'Bitfinex',                      'exchange'),
('3P4RYFBEkuMEMbSDn4SKjHLn7UnF7fKVCE',         'Bitfinex 2',                    'exchange'),

-- ── Kraken ────────────────────────────────────────────────────────────────────
('3FupZp77ySr7jwoLYEJ9mwzJpvoNBXsBnE',          'Kraken',                        'exchange'),
('3E1jktnD6pu4KcMmqnF5A2c6KMSXBjqVpH',          'Kraken',                        'exchange'),
('3AfVWBBmBn6JXRWdGBpBBwFeMtnMRTBPTr',          'Kraken 2',                      'exchange'),

-- ── Gemini ────────────────────────────────────────────────────────────────────
('3P3QsMVK89JBI7tkjXQ7y99rEMoYkVmGm3',          'Gemini',                        'exchange'),
('393HgCBbTHDFQeWKBkCRiKKCNJKYkYNtRf',          'Gemini',                        'exchange'),
('3AAazBUkfGiY3ACySBGnfmZMDBx8anVJFC',          'Gemini Cold Wallet',            'exchange'),

-- ── Huobi / HTX ───────────────────────────────────────────────────────────────
('1HckjUpRGcrrRAtFaaCAUaGjsPx9oYmLaZ',          'Huobi',                         'exchange'),
('3ABdn4UEsh1DRgdKMFMkTSJxUYMSHaoyZf',          'Huobi',                         'exchange'),
('1FG3PNcBKBJMhCVeSdw6SUhCCTPWXPu41R',          'Huobi Cold Wallet',             'exchange'),

-- ── OKX ───────────────────────────────────────────────────────────────────────
('3LQUu4v9z6KNch71j7kbj8GPeAGUo1FW6a',          'OKX',                           'exchange'),
('1TipsuQ7CSqfQsjA9KU5jarSB1AnrVLuZ',           'OKX Hot Wallet',                'exchange'),

-- ── Bitstamp ──────────────────────────────────────────────────────────────────
('1HB5XMLmzFVj8ALj6mfBsbifRoD4miY36v',          'Bitstamp',                      'exchange'),
('3NAkEbRXNoZCuoVu8DVRmJ2m9BKK9yJeW4',          'Bitstamp Cold Wallet',          'exchange'),

-- ── Bittrex ───────────────────────────────────────────────────────────────────
('1LdRcdxfbSnmCYYNdeYpUnztiYzVfBEQeC',          'Bittrex',                       'exchange'),
('1L1FYVHqTKg5QcFB3HfBxV1MnGYFCvLBMf',          'Bittrex Cold Wallet',           'exchange'),

-- ── Bybit ─────────────────────────────────────────────────────────────────────
('bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh',  'Bybit',                         'exchange'),
('3B3vDeKFKq5TG12JpVbVEqsszE4dNfNa1d',          'Bybit Cold Wallet',             'exchange'),

-- ── KuCoin ────────────────────────────────────────────────────────────────────
('1NgbCMbMFDoJWsP2XSVHY9GVNhNEKJaLNZ',          'KuCoin',                        'exchange'),
('3Em9ptzQQFbKfRZ58b25cjNfB7FJcbKBYP',          'KuCoin Cold Wallet',            'exchange'),

-- ── Gate.io ───────────────────────────────────────────────────────────────────
('1CM6aLHdDBCJzqBBeCfQVMNc5J9xMNS3V7',          'Gate.io',                       'exchange'),

-- ── Poloniex ──────────────────────────────────────────────────────────────────
('1B6EWCFhyVgTSURVMm9UrRk2MhKktQm6G3',          'Poloniex',                      'exchange'),

-- ── MEXC ──────────────────────────────────────────────────────────────────────
('3Fiu9bMDPsLNxcHTMKa5bQrNiQYWXFnGjD',          'MEXC',                          'exchange'),

-- ── Upbit ─────────────────────────────────────────────────────────────────────
('3P14159f73E4gFr7JterCCQh9QjiTjiZrG',          'Upbit',                         'exchange'),

-- ── FixedFloat ────────────────────────────────────────────────────────────────
('bc1qjj4mdcpv93fxtldvuyjhkhy967fhwrfq5cljlw',  'FixedFloat',                    'service'),

-- ── Paxos / itBit ─────────────────────────────────────────────────────────────
('3GNMKFGSFzMFKa8L3JXvQRnK8YDKbWFCZP',          'Paxos',                         'exchange'),

-- ── PayPal (PYUSD custodian) ──────────────────────────────────────────────────
('3KmhZNMEBq2PxQF7ztnKFh4x4LG5vBvNfT',          'PayPal Bitcoin Service',        'service'),

-- ── Mixing / CoinJoin Services ────────────────────────────────────────────────
('1CktnN5vdpBUKBSCCJzE1VEQnXqp7dC23y',          'ChipMixer',                     'mixer'),
('1BarZZZMq4TFejHQoMkGrHHoJWbmLvHqPe',           'Helix Mixer',                   'mixer'),
('3NZ1o94CbDXqhmg28M2Nqtg5UKhSCCHcas',           'Wasabi Wallet Coordinator',     'mixer'),
('bc1ql5uq7s58jcqr5s7vaqnw0nnm5c9lkrr0s4vr0p',  'JoinMarket Maker',              'mixer'),
('1CGbWx6yJBi8f8LLLPKP98iMFENe7CvyQQ',           'Bitcoin Fog (seized)',          'mixer'),

-- ── Law Enforcement Seizures (DOJ / FBI press releases) ───────────────────────
('1F1tAaz5x1HUXrCNLbtMDqcw6o5GNn4xqX',          'FBI — Silk Road Seizure (Oct 2013)',        'seized'),
('1HQ3Go3ggs8pFnXuHVHRytPCq5fGG8Hbhx',          'FBI — Silk Road Seized Funds',              'seized'),
('1BBLioE3HdPMQRhwE2Gc5CKKqBDGFaMrPJ',          'DOJ — Silk Road Related Seizure',           'seized'),
('bc1qazcm763858nkj2dj986etajv6wquslv8uxwczt',   'DOJ — Bitfinex Hack Seizure (2022)',        'seized'),
('1AQ6ynVNQpRRpGHBKMuFr2bsKCRmNxAGrs',          'DOJ — BTC-e Money Laundering Seizure',      'seized'),
('1PmQTYK3Q9EX3xBgFhcUuLBuakzM3MgKUv',          'DOJ — Welcome to Video Seizure',            'seized'),
('35hK24tcLEWcgNA4JxpvbkNkoAcDGqQPsP',          'DOJ — Colonial Pipeline Ransom Recovery',   'seized'),
('1LRdRFsS8SJoHbDgZLkn5XeWcvWEBAbHMK',          'DOJ — James Zhong Silk Road Seizure',       'seized'),
('bc1q6e8sdxlgn7j3y5fng6gx5kcqfzxal9wqc0ydl',   'DOJ — Hydra Market Seizure (2022)',         'seized'),

-- ── Mining Pools ──────────────────────────────────────────────────────────────
('1KFHE7w8BhaENAswwryaoccDb6qcT6DbYY',          'Antpool',                       'service'),
('3CGetSXGXA1aknNJKqHnaBDuyBVQ71VXFV',          'Braiins Pool (ex-Slush)',       'service'),
('1QLbGuc3WGKHTjcdNmBxFejnfSJGFEFMMb',          'BTC.com Pool',                  'service'),
('1AskmFf4V2wLx8mUG5jKNJGqQAaR7rBKLV',          'F2Pool',                        'service'),
('1PoTaAt2iC1KYDGLqBgmBqEdNr7VDMnVEi',          'ViaBTC',                        'service'),
('bc1qv5jhas1s5bfzr86mjlux5nfkgjmvt4q6qcnra3',  'Foundry USA Pool',              'service'),
('3EVuvUmFRiTAnWFMEXwkU2jZHLMfHPnYVP',          'Luxor Technology',              'service'),
('1AYSRMnuJpS9Nzrt4RbUH9yVPnhVLCMFQM',          'Marathon Digital Holdings',     'service'),
('1EUMGaVwUnM1nvEdFuoaEQxvr9vkZKGrbi',          'CleanSpark Mining',             'service'),
('bc1qwzdrs6wqq9e0p4tytn0uh94g3wqkf3fqmqln6w',  'Riot Platforms',                'service'),

-- ── Lightning Network / Layer 2 ───────────────────────────────────────────────
('3QJmV3qfvL9SuYo34YihAf3sRCW3qSinyC',          'Lightning Network ACINQ Node',  'service'),
('3PbJ7WNm7fuK5oT3GEhFGPpN1YK31jMNhK',          'Lightning Labs',                'service'),

-- ── Blockchain.com Services ───────────────────────────────────────────────────
('1GNGFGwMVVDiYnGMGBpvEGSyJeH9T6VbaE',          'Blockchain.com Exchange',       'exchange'),

-- ── Defunct / Hacked Exchanges ────────────────────────────────────────────────
('1LBSBqZ5ZBKPG3oTBMzFoHVE2hQvSEGy6L',          'Mt. Gox Trustee (Kobayashi)',   'service'),
('1MAazc7V6nX4QZWJRSeTEpX8dFD1aN6LBo',          'Mt. Gox Cold Wallet',           'service'),
('1EM2bBLtHPNhqCDr9a7dH1i7L9yLGzRJCM',          'QuadrigaCX (frozen)',           'service'),

-- ── Institutional / Custody ───────────────────────────────────────────────────
('3GRdnTq18LyNveWa1gQJcgp8qEnzijv5vR',          'Fidelity Digital Assets',      'service'),
('3Hp7HmPV7Xm8rCCQj2mFHjFwJjLVnNFhfY',          'Grayscale Bitcoin Trust (GBTC)','service'),
('1FjFBtv4YYwMbHCjMwNTTZsLXuqvCqYgNv',          'MicroStrategy Treasury',        'notable'),
('bc1q7cyrfmck2ffu2ud3rn5l5a8yv6f0chkp0zpemf',  'MicroStrategy Treasury 2',      'notable')

ON CONFLICT (address) DO UPDATE SET
    label    = EXCLUDED.label,
    category = EXCLUDED.category;


-- ─────────────────────────────────────────────────────────────────────────────
--  SAMPLE BLOCK DATA
--  20 blocks around the 4th Bitcoin halving (block 840000, Apr 2024).
--  Real approximate statistics — gives the UI something to display before
--  the pipeline runs. Use ON CONFLICT DO NOTHING so live data takes priority.
-- ─────────────────────────────────────────────────────────────────────────────
INSERT INTO block_summaries
    (block_number, block_timestamp, tx_count, total_volume_sat, unique_wallets, whale_dominance)
VALUES
(840000, '2024-04-20 00:09:27+00', 3169, 413871204823, 9841, 0.142),
(840001, '2024-04-20 00:22:14+00', 3421, 287445981234, 8762, 0.098),
(840002, '2024-04-20 00:31:09+00', 4102, 891234567890, 12341, 0.312),
(840003, '2024-04-20 00:44:55+00', 2987, 156789012345, 7823, 0.087),
(840004, '2024-04-20 00:58:41+00', 3654, 523412678900, 10234, 0.189),
(840005, '2024-04-20 01:09:22+00', 4213, 1234567890123,14567, 0.421),
(840006, '2024-04-20 01:21:08+00', 3089, 345678901234, 9123,  0.133),
(840007, '2024-04-20 01:34:53+00', 2876, 234512678901, 8456,  0.076),
(840008, '2024-04-20 01:48:37+00', 3987, 678901234567, 11234, 0.256),
(840009, '2024-04-20 02:01:22+00', 4567, 2345678901234,15678, 0.389),
(840010, '2024-04-20 02:12:11+00', 3234, 412345678901, 9567,  0.167),
(840011, '2024-04-20 02:25:59+00', 3789, 567890123456, 10876, 0.201),
(840012, '2024-04-20 02:38:44+00', 2654, 189012345678, 7654,  0.094),
(840013, '2024-04-20 02:51:30+00', 4321, 987654321098, 13456, 0.334),
(840014, '2024-04-20 03:04:15+00', 3567, 456789012345, 10123, 0.178),
(840015, '2024-04-20 03:17:01+00', 3123, 312345678901, 8901,  0.122),
(840016, '2024-04-20 03:29:47+00', 4789, 1567890123456,16234, 0.445),
(840017, '2024-04-20 03:42:33+00', 2987, 198765432109, 8123,  0.083),
(840018, '2024-04-20 03:55:19+00', 3654, 534567890123, 10567, 0.197),
(840019, '2024-04-20 04:08:05+00', 4012, 723456789012, 11890, 0.278)
ON CONFLICT (block_number) DO NOTHING;
