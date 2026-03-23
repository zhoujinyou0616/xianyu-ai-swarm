import { DefaultTheme as NavigationDefaultTheme } from '@react-navigation/native';
import { MD3LightTheme } from 'react-native-paper';

export const xianyuColors = {
  primary: '#FFB400',
  primaryDeep: '#FF8A00',
  primarySoft: '#FFE6A3',
  primaryWash: '#FFF7D6',
  background: '#FFF9EE',
  surface: '#FFFDF8',
  card: '#FFFFFF',
  text: '#2F2416',
  textMuted: '#7A6854',
  line: '#F1DFC2',
  danger: '#E85B3A',
  success: '#2F9E6D',
  info: '#3B82F6',
  vip: '#FFB400',
};

export const xianyuShadow = {
  shadowColor: '#E3A93B',
  shadowOffset: { width: 0, height: 10 },
  shadowOpacity: 0.1,
  shadowRadius: 18,
  elevation: 4,
};

export const xianyuPaperTheme = {
  ...MD3LightTheme,
  roundness: 18,
  colors: {
    ...MD3LightTheme.colors,
    primary: xianyuColors.primaryDeep,
    onPrimary: '#FFFFFF',
    secondary: xianyuColors.primary,
    onSecondary: xianyuColors.text,
    background: xianyuColors.background,
    surface: xianyuColors.surface,
    surfaceVariant: xianyuColors.primaryWash,
    onSurface: xianyuColors.text,
    onSurfaceVariant: xianyuColors.textMuted,
    outline: xianyuColors.line,
    outlineVariant: '#F6EAD5',
    error: xianyuColors.danger,
  },
};

export const xianyuNavigationTheme = {
  ...NavigationDefaultTheme,
  colors: {
    ...NavigationDefaultTheme.colors,
    background: xianyuColors.background,
    card: xianyuColors.surface,
    text: xianyuColors.text,
    border: xianyuColors.line,
    primary: xianyuColors.primaryDeep,
  },
};
