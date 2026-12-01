import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import { FeaturedPlay, FEATURED_PLAY } from '../landing/FeaturedPlay'

it('plays local footage and links to its real Film Room entry and source', () => {
  render(<FeaturedPlay />)
  expect(screen.getByLabelText(/Odell Beckham Jr. route-following replay/)).toHaveAttribute('src', '/demo/replay/clip.mp4')
  expect(screen.getByRole('link', { name: /Open in Film Room/ })).toHaveAttribute('href', '#/workspace/featured')
  expect(screen.getByRole('link', { name: /Original NFL source/ })).toHaveAttribute('href', FEATURED_PLAY.watchUrl)
  expect(screen.getByText(/Track IDs are model assignments/)).toBeInTheDocument()
})
