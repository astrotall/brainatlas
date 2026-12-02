import { render, screen } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import { describe, expect, it } from 'vitest';
import { workbookTopicPath } from '@/shared/config';
import { i18n } from '@/shared/i18n';
import { HOME_TOPICS } from '../config/home-content';
import { KnowledgeMapSection } from './knowledge-map-section';

describe('KnowledgeMapSection', () => {
  it('links every course topic, and only those, to its own lesson by name', () => {
    render(
      <I18nextProvider i18n={i18n}>
        <KnowledgeMapSection />
      </I18nextProvider>,
    );
    const t = i18n.getFixedT(i18n.language, 'home');

    expect(screen.getAllByRole('link')).toHaveLength(HOME_TOPICS.length);
    HOME_TOPICS.forEach(({ id, lesson }) => {
      const name = `${t('map.openLesson')}: ${t(`map.topics.${id}.title`)}`;
      expect(screen.getByRole('link', { name })).toHaveAttribute('href', workbookTopicPath(lesson));
    });
  });
});
