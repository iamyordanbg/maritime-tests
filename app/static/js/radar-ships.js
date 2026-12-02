// app/static/js/radar-ships.js
// Landing page: random sample ship data for the radar info boxes (window.RadarShips.profile()). Decorative only — all names, ports and numbers are invented samples.

(function () {
    const PREFIX = ['MV', 'MT', 'MV', 'MV'];
    const NAMES = ['AEGEAN STAR', 'NORDIC BREEZE', 'BLACK SEA PIONEER', 'ATLANTIC DAWN', 'PACIFIC VOYAGER', 'ORION TRADER', 'ADRIATIC SPIRIT',
        'DANUBE PRIDE', 'NORTHERN LIGHT', 'CAPE HORIZON', 'MARITIME HOPE', 'SILVER WAVE', 'BOSPHORUS EXPRESS', 'GOLDEN ANCHOR', 'BALTIC CARRIER',
        'LIBERTY ROSE', 'CORAL BAY', 'IONIAN QUEEN', 'POLARIS', 'VEGA TRADER', 'STORM PETREL', 'ARCTIC FOX', 'EASTERN PEARL', 'SEA FALCON'];
    const PORTS = ['Varna', 'Burgas', 'Constanta', 'Piraeus', 'Rotterdam', 'Hamburg', 'Antwerp', 'Genoa', 'Valencia', 'Istanbul', 'Odessa',
        'Alexandria', 'Singapore', 'Algeciras', 'Marseille', 'Trieste', 'Thessaloniki', 'Gdansk', 'Felixstowe', 'Port Said', 'Novorossiysk', 'Suez'];
    // type: [LOA m], [beam m], [draft m], [power kW], [speed kn]
    const TYPES = {
        'Container ship': [[180, 366], [28, 51], [9, 15], [15000, 70000], [14, 22]],
        'Bulk carrier': [[180, 300], [28, 50], [10, 18], [8000, 18000], [10, 14]],
        'Oil tanker': [[180, 330], [32, 60], [11, 21], [9000, 30000], [11, 15]],
        'Chemical tanker': [[120, 185], [20, 30], [7, 11], [5000, 9000], [12, 15]],
        'Ro-Ro cargo': [[130, 200], [22, 30], [6, 8], [9000, 20000], [15, 20]],
        'General cargo': [[90, 150], [15, 23], [5, 8], [2000, 5000], [10, 13]],
        'LNG carrier': [[270, 300], [43, 50], [11, 12.5], [25000, 35000], [16, 19]],
        'Car carrier': [[160, 200], [28, 32], [8, 9], [10000, 15000], [16, 19]],
    };
    const pick = a => a[Math.floor(Math.random() * a.length)];
    const between = (r, dec) => { const v = r[0] + Math.random() * (r[1] - r[0]); return dec ? Math.round(v * 10) / 10 : Math.round(v); };

    function profile() {
        const type = pick(Object.keys(TYPES)), r = TYPES[type];
        const from = pick(PORTS); let to = pick(PORTS); while (to === from) to = pick(PORTS);
        return {
            name: pick(PREFIX) + ' ' + pick(NAMES), type, from, to,
            loa: between(r[0]), beam: between(r[1]), draft: between(r[2], true), kw: Math.round(between(r[3]) / 100) * 100,
            kn: between(r[4], true),
        };
    }
    window.RadarShips = { profile };
})();
