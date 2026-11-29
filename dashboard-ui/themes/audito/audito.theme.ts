// The audito theme. `astryx experimental theme editor` wrote this file once and never changes it again.
// The checked settings live in audito.settings.json and the generated audito.settings.ts;
// change them with `astryx experimental theme editor set audito ...`. Add your own changes below: they win over the settings.
import {defineTheme} from '@astryxdesign/core/theme';
import {auditoSettings} from './audito.settings';

export const auditoTheme = defineTheme({
  extends: auditoSettings,
  name: 'audito',
});
