import { useMutation } from '@tanstack/react-query';
import type { SubmitReviewHandler } from '../model/review-draft';
import { postReview } from './post-review';

export const usePostReview = (): SubmitReviewHandler => {
  const { mutateAsync } = useMutation({ mutationFn: postReview });
  return mutateAsync;
};
