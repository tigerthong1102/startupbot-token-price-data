// Reproducible public catalog fixture; no account data or personalized configuration.
import entries from '../data/startupbot-connections.json' with {type:'json'};
export const support=()=>structuredClone(entries);
