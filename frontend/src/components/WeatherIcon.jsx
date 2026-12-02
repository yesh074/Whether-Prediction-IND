import { Sun, Cloud, CloudRain, CloudLightning, CloudFog, Snowflake } from 'lucide-react';

export default function WeatherIcon({ icon = 'clear', size = 20, color }) {
  const props = { size };
  switch (icon) {
    case 'clear':
      return <Sun {...props} color={color || '#facc15'} />;
    case 'rain':
      return <CloudRain {...props} color={color || '#38bdf8'} />;
    case 'storm':
      return <CloudLightning {...props} color={color || '#f97316'} />;
    case 'fog':
      return <CloudFog {...props} color={color || '#94a3b8'} />;
    case 'snow':
      return <Snowflake {...props} color={color || '#bae6fd'} />;
    default:
      return <Cloud {...props} color={color || '#93c5fd'} />;
  }
}
